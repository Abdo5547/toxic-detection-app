from fastapi import APIRouter
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from app.services.classifier import SMDTClassifier

router = APIRouter()

class TextRequest(BaseModel):
    text: str

@router.post("/analyze", response_class=PlainTextResponse)
async def analyze_raw_text(request: TextRequest):
    classifier = SMDTClassifier() 
    res = classifier.analyze_text(request.text)
    
    if "error" in res:
        return f"Erreur d'analyse : {res['error']}"
    
    # 1. Reconstruction du bloc principal
    report = f"📝 Texte : {request.text}\n"
    report += f"   Toxique ?          {'OUI' if res['is_toxic'] else 'non'}  (probabilité = {res['toxicity_score']:.3f}, seuil = {classifier.THR_TOXIC})\n"
    
    groupe = res['target_group'] or "aucun"
    report += f"   Groupe visé :      {groupe}  (confiance = {res['target_confidence']:.3f})\n"
    
    types_det = ", ".join(res['behaviors'].keys()) if res['behaviors'] else "aucun"
    report += f"   Types détectés :   {types_det}\n"
    
    risques_det = ", ".join(res['risks'].keys()) if res['risks'] else "aucun"
    report += f"   Risque détresse :  {risques_det}\n\n"
    
    # 2. Reconstruction des probabilités brutes
    report += "   --- Détail des probabilités brutes (avant seuil) ---\n"
    
    report += "   Groupe visé (toutes les classes) :\n"
    for cls, p in sorted(res["identity_all_probs"].items(), key=lambda x: -x[1]):
        report += f"      {cls:<16s} {p:.3f}\n"
        
    report += "   Type de préjudice (seuil entre parenthèses) :\n"
    for cls, p in sorted(res["behavior_all_probs"].items(), key=lambda x: -x[1]):
        marker = "✅" if p >= classifier.THR_BEHAVIOR[cls] else "  "
        report += f"      {marker} {cls:<16s} {p:.3f}  (seuil={classifier.THR_BEHAVIOR[cls]:.3f})\n"
        
    report += "   Risque détresse (seuil entre parenthèses) :\n"
    for cls, p in sorted(res["risk_all_probs"].items(), key=lambda x: -x[1]):
        marker = "✅" if p >= classifier.THR_RISK[cls] else "  "
        report += f"      {marker} {cls:<16s} {p:.3f}  (seuil={classifier.THR_RISK[cls]:.3f})\n"

    return report