print("SCRIPT STARTED SUCCESSFULLY")
import os
import random
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm
from PIL import Image
import albumentations as A
from albumentations.pytorch import ToTensorV2
import timm
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, f1_score
import matplotlib.pyplot as plt
import argparse

# -------------------------------
# Dataset Class
# -------------------------------
class ImageFolderDataset(Dataset):
    def __init__(self, samples, class2idx, transform=None):
        self.samples = samples
        self.class2idx = class2idx
        self.transform = transform

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        path, label = self.samples[idx]
        image = Image.open(path).convert("RGB")
        image = np.array(image)

        if self.transform:
            image = self.transform(image=image)["image"]

        return image, self.class2idx[label]


# -------------------------------
# Helper Functions
# -------------------------------
def get_image_paths(root_dir):
    root = Path(root_dir)
    samples = []
    classes = sorted([p.name for p in root.iterdir() if p.is_dir()])

    for c in classes:
        for img_path in (root / c).glob("*"):
            if img_path.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                samples.append((str(img_path), c))

    return samples, classes


def create_splits(samples, val_ratio=0.15, test_ratio=0.10, seed=42):
    labels = [label for _, label in samples]
    train_val, test = train_test_split(samples, test_size=test_ratio, stratify=labels, random_state=seed)
    tv_labels = [label for _, label in train_val]
    val_size = val_ratio / (1 - test_ratio)
    train, val = train_test_split(train_val, test_size=val_size, stratify=tv_labels, random_state=seed)
    return train, val, test


def mixup_data(x, y, alpha=0.4):
    if alpha <= 0:
        return x, y, None, 1.0
    lam = np.random.beta(alpha, alpha)
    batch_size = x.size()[0]
    index = torch.randperm(batch_size).to(x.device)
    mixed_x = lam * x + (1 - lam) * x[index, :]
    y_a, y_b = y, y[index]
    return mixed_x, y_a, y_b, lam
# -------------------------------
# TRAINING FUNCTION
# -------------------------------
def main(args):

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("Using device:", device)

    # Load dataset
    samples, classes = get_image_paths(args.images_dir)
    print(f"Found {len(samples)} images across {len(classes)} classes.")

    class2idx = {cls: i for i, cls in enumerate(classes)}
    num_classes = len(classes)

    # Split dataset
    train_samples, val_samples, test_samples = create_splits(samples)

    # Augmentations
    train_tf = A.Compose([
        A.LongestMaxSize(max_size=args.img_size),
        A.PadIfNeeded(args.img_size, args.img_size),
        A.RandomCrop(args.img_size, args.img_size),
        A.HorizontalFlip(p=0.5),
        A.RandomBrightnessContrast(p=0.6),
        A.ColorJitter(p=0.4),
        A.ShiftScaleRotate(shift_limit=0.1, scale_limit=0.15, rotate_limit=20, p=0.6),
        A.Normalize(),
        ToTensorV2(),
    ])

    test_tf = A.Compose([
        A.LongestMaxSize(max_size=args.img_size),
        A.PadIfNeeded(args.img_size, args.img_size),
        A.CenterCrop(args.img_size, args.img_size),
        A.Normalize(),
        ToTensorV2(),
    ])

    # Create datasets
    train_ds = ImageFolderDataset(train_samples, class2idx, train_tf)
    val_ds   = ImageFolderDataset(val_samples, class2idx, test_tf)
    test_ds  = ImageFolderDataset(test_samples, class2idx, test_tf)

    # Loaders
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size)
    test_loader = DataLoader(test_ds, batch_size=args.batch_size)

    # Model
    model = timm.create_model("efficientnet_b3", pretrained=True, num_classes=num_classes)
    model.to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.cuda.amp.GradScaler()

    # Tracking variables
    train_losses = []
    val_losses = []
    train_accs = []
    val_accs = []
    best_f1 = 0

    # --------------------------
    # Training Loop
    # --------------------------
    for epoch in range(1, args.epochs + 1):
        print(f"\nEpoch {epoch}/{args.epochs}")

        model.train()
        total_loss = 0
        preds, targs = [], []

        for imgs, labels in tqdm(train_loader):
            imgs, labels = imgs.to(device), labels.to(device)
            imgs, y_a, y_b, lam = mixup_data(imgs, labels, args.mixup_alpha)

            optimizer.zero_grad()
            with torch.cuda.amp.autocast():
                out = model(imgs)
                loss = lam * criterion(out, y_a) + (1 - lam) * criterion(out, y_b)

            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()

            total_loss += loss.item()
            preds.extend(out.argmax(1).cpu().numpy())
            targs.extend(labels.cpu().numpy())

        train_loss = total_loss / len(train_loader)
        train_acc = accuracy_score(targs, preds)
        train_losses.append(train_loss)
        train_accs.append(train_acc)
        # ---------------------------
        # VALIDATION
        # ---------------------------
        model.eval()
        val_loss_sum = 0
        val_preds, val_targets = [], []

        with torch.no_grad():
            for imgs, labels in val_loader:
                imgs, labels = imgs.to(device), labels.to(device)

                out = model(imgs)
                loss = criterion(out, labels)

                val_loss_sum += loss.item()
                val_preds.extend(out.argmax(1).cpu().numpy())
                val_targets.extend(labels.cpu().numpy())

        val_loss = val_loss_sum / len(val_loader)
        val_acc = accuracy_score(val_targets, val_preds)
        val_losses.append(val_loss)
        val_accs.append(val_acc)

        scheduler.step()

        # Save best model
        f1 = f1_score(val_targets, val_preds, average="macro")
        if f1 > best_f1:
            best_f1 = f1
            torch.save(model.state_dict(), "best_model.pth")
            print(f"✔ Saved Best Model! F1={f1:.4f}")

        print(f"Train Loss={train_loss:.4f} | Train Acc={train_acc:.4f}")
        print(f"Val   Loss={val_loss:.4f} | Val   Acc={val_acc:.4f}")

    # ---------------------------
    # TRAINING GRAPHS
    # ---------------------------
    epochs = range(1, args.epochs + 1)

    # Loss Curve
    plt.plot(epochs, train_losses, label="Train Loss")
    plt.plot(epochs, val_losses, label="Val Loss")
    plt.legend()
    plt.title("Loss Curve")
    plt.grid()
    plt.savefig("loss_curve.png")
    plt.close()

    # Accuracy Curve
    plt.plot(epochs, train_accs, label="Train Accuracy")
    plt.plot(epochs, val_accs, label="Val Accuracy")
    plt.legend()
    plt.title("Accuracy Curve")
    plt.grid()
    plt.savefig("accuracy_curve.png")
    plt.close()

    # Combined Graph
    plt.plot(epochs, train_losses, label="Train Loss")
    plt.plot(epochs, val_losses, label="Val Loss")
    plt.plot(epochs, train_accs, label="Train Accuracy")
    plt.plot(epochs, val_accs, label="Val Accuracy")
    plt.legend()
    plt.title("Accuracy vs Loss")
    plt.grid()
    plt.savefig("accuracy_vs_loss.png")
    plt.close()


# -------------------------------
# MAIN (Argument Parser)
# -------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--images_dir", type=str, required=True)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch_size", type=int, default=16)
    parser.add_argument("--img_size", type=int, default=300)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--mixup_alpha", type=float, default=0.2)

    args = parser.parse_args()
    main(args)
