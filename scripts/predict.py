import torch
import torch.nn.functional as F
import timm
import numpy as np
from PIL import Image
import albumentations as A
from albumentations.pytorch import ToTensorV2

class FoodClassifier:
    def __init__(self, model_path, classes):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

        self.model = timm.create_model("efficientnet_b3", pretrained=False, num_classes=len(classes))
        self.model.load_state_dict(torch.load(model_path, map_location=self.device))
        self.model.to(self.device)
        self.model.eval()

        self.classes = classes

        self.tf = A.Compose([
            A.LongestMaxSize(max_size=300),
            A.PadIfNeeded(300, 300),
            A.CenterCrop(300, 300),
            A.Normalize(),
            ToTensorV2(),
        ])

    def predict_image(self, img_path):
        img = Image.open(img_path).convert("RGB")
        img = np.array(img)

        img = self.tf(image=img)["image"].unsqueeze(0).to(self.device)

        with torch.no_grad():
            output = self.model(img)
            prob = F.softmax(output, dim=1)
            confidence, pred_idx = torch.max(prob, dim=1)

        return self.classes[pred_idx.item()], float(confidence.item() * 100)
