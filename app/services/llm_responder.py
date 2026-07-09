import torch
from transformers import pipeline
from app.core.config import logger

class ConversationalBrain:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(ConversationalBrain, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'llm'):
            logger.info("⏳ Loading Qwen2.5-1.5B (English Mode)...")
            
            # Using the 1.5B model which is very light for your GPU
            model_id = "Qwen/Qwen2.5-1.5B-Instruct"
            
            try:
                self.llm = pipeline(
                    "text-generation",
                    model=model_id,
                    torch_dtype=torch.float16,
                    device="cuda" if torch.cuda.is_available() else "cpu"
                )
                logger.info("✅ LLM Local (Qwen) ready on CUDA!")
            except Exception as e:
                logger.error(f"Error loading LLM: {e}")

    def generate_response(self, user_text: str, smdt_analysis: dict) -> str:
        if not hasattr(self, 'llm'):
            return "Error: Language model not loaded."

        # Logic for context
        is_toxic = smdt_analysis.get('is_toxic', False)
        risks = smdt_analysis.get('risks', {})
        
        context_instruction = "neutral."
        if is_toxic:
            context_instruction = "toxic. Please provide a firm but professional moderation notice."
        elif risks:
            context_instruction = "in emotional distress. Please respond with extreme empathy, kindness, and provide gentle support."

        # Refined English Prompt
        prompt = f"""<|im_start|>system
You are a professional and compassionate human moderator. The user's message has been diagnosed as: {context_instruction}.
Respond directly to the user in English. Be natural, concise, and helpful (max 3 sentences). Do not mention that you are an AI.<|im_end|>
<|im_start|>user
{user_text}<|im_end|>
<|im_start|>assistant
"""

        try:
            result = self.llm(
                prompt,
                max_new_tokens=100,
                do_sample=True,
                temperature=0.7,
                return_full_text=False
            )
            return result[0]['generated_text'].strip()
            
        except Exception as e:
            logger.error(f"Generation error: {e}")
            return "I hear you. Would you like to talk about this?"