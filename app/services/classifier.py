import os
import json
import numpy as np
import torch
import torch.nn as nn
from transformers import AutoTokenizer, AutoModel
from app.core.config import logger

# ==============================================================================
# 1. ARCHITECTURE DU MODÈLE
# ==============================================================================
class MultiHeadToxicityModel(nn.Module):
    def __init__(self, backbone, hidden_size, n_identity, n_behavior, n_risk,
                 head_hidden=128, dropout=0.2):
        super().__init__()
        self.backbone = backbone

        def make_head(out_dim):
            return nn.Sequential(
                nn.Linear(hidden_size, head_hidden),
                nn.GELU(),
                nn.Dropout(dropout),
                nn.Linear(head_hidden, out_dim),
            )

        self.head_toxic = make_head(1)
        self.head_identity = make_head(n_identity)
        self.head_behavior = make_head(n_behavior)
        self.head_risk = make_head(n_risk)

    def forward(self, input_ids, attention_mask):
        out = self.backbone(input_ids=input_ids, attention_mask=attention_mask)
        cls_repr = out.last_hidden_state[:, 0, :]
        return {
            "toxic": self.head_toxic(cls_repr),
            "identity": self.head_identity(cls_repr),
            "behavior": self.head_behavior(cls_repr),
            "risk": self.head_risk(cls_repr),
        }

# ==============================================================================
# 2. LE SERVICE SINGLETON (Logique exacte de votre script)
# ==============================================================================
class SMDTClassifier:
    _instance = None

    IDENTITY_CLASSES = [
        "Race_Ethnicity", "Religion", "Sexism_Gender", "Disability",
        "Age", "Body", "Politics", "Aucun_Groupe",
    ]
    BEHAVIOR_CLASSES = [
        "Insult", "Threat", "Obscene", "Profanity",
        "Cyberbullying", "Trolling", "Hate_Speech",
    ]
    RISK_CLASSES = ["Self_Harm", "Mental_Health"]

    # Vos seuils optimisés
    THR_TOXIC = 0.546
    THR_BEHAVIOR = {
        "Insult": 0.605, "Threat": 0.715, "Obscene": 0.616,
        "Profanity": 0.627, "Cyberbullying": 0.597, "Trolling": 0.606,
        "Hate_Speech": 0.616,
    }
    THR_RISK = {
        "Self_Harm": 0.581, "Mental_Health": 0.603,
    }

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(SMDTClassifier, cls).__new__(cls)
        return cls._instance

    def __init__(self, model_dir: str = "./smdt_output/best_model", backbone_name: str = "roberta-base"):
        if not hasattr(self, 'model'):
            logger.info(f"Chargement du modèle SMDT depuis '{model_dir}'...")
            
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.max_length = 128
            
            if not os.path.exists(model_dir):
                logger.error(f"Le dossier {model_dir} est introuvable.")
                return

            try:
                self.tokenizer = AutoTokenizer.from_pretrained(model_dir)

                hparams_path = os.path.join(model_dir, "hparams.json")
                if os.path.exists(hparams_path):
                    with open(hparams_path) as f:
                        best_hparams = json.load(f)
                else:
                    best_hparams = {"head_hidden": 128, "dropout": 0.2}

                backbone = AutoModel.from_pretrained(backbone_name)
                
                self.model = MultiHeadToxicityModel(
                    backbone=backbone,
                    hidden_size=backbone.config.hidden_size,
                    n_identity=len(self.IDENTITY_CLASSES),
                    n_behavior=len(self.BEHAVIOR_CLASSES),
                    n_risk=len(self.RISK_CLASSES),
                    head_hidden=best_hparams.get("head_hidden", 128),
                    dropout=best_hparams.get("dropout", 0.2),
                )

                # Chargement d'abord sur CPU pour éviter les bugs
                state_dict = torch.load(os.path.join(model_dir, "model.pt"), map_location="cpu")
                self.model.load_state_dict(state_dict, strict=True)
                
                # ON DÉPLACE TOUT LE MODÈLE SUR LE GPU ICI (Cela règle l'erreur device!)
                self.model = self.model.to(self.device)
                self.model.eval()
                
                logger.info(f"Modèle SMDT chargé avec succès sur {self.device} ! ✅")
            except Exception as e:
                logger.error(f"Erreur d'initialisation : {str(e)}")

    def analyze_text(self, text: str) -> dict:
        if not hasattr(self, 'model'):
            return {"error": "Modèle non initialisé"}
            
        if not text or not text.strip():
            return {"error": "Texte vide"}

        try:
            enc = self.tokenizer(
                [text], 
                truncation=True, 
                padding=True, 
                max_length=self.max_length, 
                return_tensors="pt"
            )
            
            input_ids = enc["input_ids"].to(self.device)
            attention_mask = enc["attention_mask"].to(self.device)
            
            with torch.no_grad():
                logits = self.model(input_ids=input_ids, attention_mask=attention_mask)
            
            # Calcul des probabilités
            toxic_prob = float(torch.sigmoid(logits["toxic"].squeeze(-1)).cpu().numpy()[0])
            identity_probs = torch.softmax(logits["identity"], dim=-1).cpu().numpy()[0]
            behavior_probs = torch.sigmoid(logits["behavior"]).cpu().numpy()[0]
            risk_probs = torch.sigmoid(logits["risk"]).cpu().numpy()[0]
            
            is_toxic = bool(toxic_prob >= self.THR_TOXIC)
            
            id_idx = int(np.argmax(identity_probs))
            identity_pred = self.IDENTITY_CLASSES[id_idx]
            identity_conf = float(identity_probs[id_idx])
            groupe_vise = identity_pred if identity_pred != "Aucun_Groupe" else None

            behaviors_detected = {
                cls: float(behavior_probs[j]) for j, cls in enumerate(self.BEHAVIOR_CLASSES) 
                if behavior_probs[j] >= self.THR_BEHAVIOR[cls]
            }

            risks_detected = {
                cls: float(risk_probs[j]) for j, cls in enumerate(self.RISK_CLASSES) 
                if risk_probs[j] >= self.THR_RISK[cls]
            }

            # NOUVEAU : On garde toutes les probabilités brutes pour l'affichage
            return {
                "is_toxic": is_toxic,
                "toxicity_score": round(toxic_prob, 3),
                "target_group": groupe_vise,
                "target_confidence": round(identity_conf, 3),
                "behaviors": behaviors_detected,
                "risks": risks_detected,
                "identity_all_probs": {cls: float(identity_probs[j]) for j, cls in enumerate(self.IDENTITY_CLASSES)},
                "behavior_all_probs": {cls: float(behavior_probs[j]) for j, cls in enumerate(self.BEHAVIOR_CLASSES)},
                "risk_all_probs": {cls: float(risk_probs[j]) for j, cls in enumerate(self.RISK_CLASSES)}
            }
            
        except Exception as e:
            logger.error(f"Erreur d'analyse IA : {str(e)}")
            return {"error": "Échec de l'analyse"}