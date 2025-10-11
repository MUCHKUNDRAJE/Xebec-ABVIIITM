import torch
import json
from pathlib import Path
from typing import List, Dict, Any
from setfit import SetFitModel, SetFitTrainer
from datasets import Dataset
import warnings
from enhanced_data import ENHANCED_DATA

class ToneClassifier:
    def __init__(self, model_name: str = "sentence-transformers/paraphrase-mpnet-base-v2"):
        self.model_name = model_name
        self.model = None
        self.label_map = {}
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Using device: {self.device}")

    def train(self, few_shot_examples: List[Dict[str, Any]], num_iterations: int = 40, num_epochs: int = 2):
        print("Starting model training...")

        labels = sorted(list(set([e["label"] for e in few_shot_examples])))
        self.label_map = {i: label for i, label in enumerate(labels)}
        label2id = {label: i for i, label in enumerate(labels)}

        for example in few_shot_examples:
            example["label"] = label2id[example["label"]]
        
        train_dataset = Dataset.from_list(few_shot_examples)

        self.model = SetFitModel.from_pretrained(self.model_name, device=self.device)

        # Suppress deprecation warning since SetFitTrainer still works
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            trainer = SetFitTrainer(
                model=self.model,
                train_dataset=train_dataset,
                num_iterations=num_iterations,
                num_epochs=num_epochs,
            )
        trainer.train()
        print("Training complete.")

    def predict(self, texts: List[str]) -> List[str]:
        if not self.model:
            raise RuntimeError("Model is not trained or loaded. Please train or load a model first.")
        
        pred_ids = self.model.predict(texts)
        
        # Convert tensors to Python integers
        pred_ids = [int(pred_id) for pred_id in pred_ids] # type: ignore
        
        predictions = [self.label_map[pred_id] for pred_id in pred_ids]
        return predictions

    def save(self, model_path: str):
        if not self.model:
            raise RuntimeError("No model has been trained yet.")
        
        model_dir = Path(model_path)
        model_dir.mkdir(parents=True, exist_ok=True)
        
        self.model.save_pretrained(model_dir)
        
        with open(model_dir / "label_map.json", "w") as f:
            json.dump(self.label_map, f, indent=4)
        
        print(f"Model saved successfully to '{model_path}'")

    @classmethod
    def load(cls, model_path: str):
        model_dir = Path(model_path)
        if not model_dir.exists():
            raise FileNotFoundError(f"Model directory not found at '{model_path}'")
        
        classifier = cls()
        classifier.model = SetFitModel.from_pretrained(model_dir, device=classifier.device)
        
        with open(model_dir / "label_map.json", "r") as f:
            label_map_str_keys = json.load(f)
            classifier.label_map = {int(k): v for k, v in label_map_str_keys.items()}
            
        print(f"Model loaded successfully from '{model_path}'")
        return classifier

if __name__ == "__main__":

    print(f"Training with {len(ENHANCED_DATA)} examples")
    print("--- Training a new model with the expanded dataset ---")
    classifier = ToneClassifier()
    classifier.train(ENHANCED_DATA, num_iterations=40, num_epochs=2)

    model_save_path = "./my_tone_classifier_model"
    classifier.save(model_save_path)
    
    print("\n--- Loading the improved model for production use ---")
    production_classifier = ToneClassifier.load(model_save_path)
    
    conversations_to_classify = [
        "Let's circle back on this next week.",                               # Should be 'professional'
        "Can you show me where to find that information?",                   # Should be 'inquisitive'
        "I'm at my wit's end with this problem.",                           # Should be 'frustrated'
        "The meeting is scheduled for 10:00 AM.",                            # Should be 'neutral'
        "What in the world were you thinking? This is a disaster.",           # Should be 'angry'
        "No problem, happy to help you out!",                                # Should be 'polite'
        "Just shoot me a message when you're free.",                         # Should be 'casual'
    ]
    
    predictions = production_classifier.predict(conversations_to_classify)
    
    print("\n--- Prediction Results ---")
    for text, tone in zip(conversations_to_classify, predictions):
        print(f"Text: '{text}'\n  └── Predicted Tone: '{tone}'")