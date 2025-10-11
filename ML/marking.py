# debate_analyzer.py
#
# An industrial-grade Python module for real-time debate scoring and analysis.
# This script uses state-of-the-art models from the Hugging Face library
# to provide a multi-faceted analysis of a debater's arguments.

import torch
import numpy as np
from transformers import pipeline
from sentence_transformers import SentenceTransformer, util

class DebateState:
    """
    Manages the state of the debate, acting as the system's memory.
    It tracks scores, chat history, claims, and other metrics for each participant.
    """
    def __init__(self, topic: str):
        """
        Initializes the debate state with a given topic.
        
        Args:
            topic (str): The central topic of the debate.
        """
        self.topic = topic
        self.participants = {
            "p1": {"score": 0, "turns": 0, "history": [], "claims": [], "evidence": [], "fallacies": 0},
            "p2": {"score": 0, "turns": 0, "history": [], "claims": [], "evidence": [], "fallacies": 0}
        }
        print("DebateState initialized.")

    def update_state(self, participant_id: str, analysis_result: dict):
        """Updates the state for a participant based on an analysis result."""
        p_state = self.participants[participant_id]
        p_state["score"] += analysis_result["total_points"]
        p_state["history"].append(analysis_result["message"])
        p_state["turns"] += 1

        for reason in analysis_result["reasoning"]:
            if reason["type"] == "claim":
                p_state["claims"].append(analysis_result["message"])
            elif reason["type"] == "evidence":
                p_state["evidence"].append(analysis_result["message"])
            elif reason["type"] == "fallacy":
                p_state["fallacies"] += 1
    
    def get_participant_state(self, participant_id: str) -> dict:
        return self.participants[participant_id]
        
    def get_full_state(self) -> dict:
        return {"topic": self.topic, "participants": self.participants}

class DebateAnalyzer:
    """
    The core ML engine for analyzing and scoring debate messages.
    It loads advanced models upon initialization and provides methods
    to analyze messages in real-time and trigger deeper contextual analysis.
    """
    # --- CONFIGURATION ---
    SIMILARITY_THRESHOLD_RELEVANT = 0.6
    SIMILARITY_THRESHOLD_OFF_TOPIC = 0.4
    JUDGE_TRIGGER_TURNS = 3 # Trigger Judge AI every 3 turns

    def __init__(self, topic: str):
        """
        Initializes the analyzer and loads all necessary ML models.
        This is a heavy operation and should be done only once per application instance.
        """
        print("Initializing DebateAnalyzer...")
        self.device = 0 if torch.cuda.is_available() else -1
        print(f"Using device: {'GPU' if self.device == 0 else 'CPU'}")

        # 1. Load Argument Mining Model (NLI)
        print("Loading NLI model for argument mining (facebook/bart-large-mnli)...")
        self.nli_classifier = pipeline(
            "zero-shot-classification",
            model="facebook/bart-large-mnli",
            device=self.device
        )

        # 2. Load Relevance Scoring Model (Sentence Transformer)
        print("Loading Sentence Transformer for relevance scoring (all-mpnet-base-v2)...")
        self.similarity_model = SentenceTransformer(
            'all-mpnet-base-v2', 
            device='cuda' if self.device == 0 else 'cpu'
        )

        # 3. Load Fallacy/Toxicity Detection Model
        print("Loading model for fallacy/toxicity detection (unitary/toxic-bert)...")
        self.toxicity_classifier = pipeline(
            "text-classification",
            model="unitary/toxic-bert",
            device=self.device
        )

        self.state = DebateState(topic)
        self.topic_embedding = self._get_embedding(self.state.topic)
        print("\nDebateAnalyzer initialized successfully. Ready for analysis.")

    def _get_embedding(self, text: str) -> np.ndarray:
        """Helper function to create a sentence embedding."""
        embedding = self.similarity_model.encode(text, convert_to_tensor=True)
        return embedding.cpu().numpy()

    def analyze_message(self, participant_id: str, message: str) -> dict:
        """
        Performs real-time analysis on a single message using the fast pipeline.
        
        Args:
            participant_id (str): 'p1' or 'p2'.
            message (str): The content of the participant's message.
            
        Returns:
            dict: A detailed breakdown of the analysis and points awarded.
        """
        total_points = 0
        reasoning = []

        # --- 1. Argument Mining (Claim/Evidence) ---
        candidate_labels = ['makes a central argument', 'provides supporting evidence', 'is conversational filler']
        nli_result = self.nli_classifier(message, candidate_labels, multi_label=False)
        if isinstance(nli_result, dict) and 'labels' in nli_result:
            top_label = nli_result['labels'][0]
        elif isinstance(nli_result, list) and len(nli_result) > 0 and isinstance(nli_result[0], dict) and 'labels' in nli_result[0]:
            nli_result = nli_result[0]
            top_label = nli_result['labels'][0]
        else:
            raise ValueError("Unexpected output format from nli_classifier: {}".format(type(nli_result)))
        
        points = 0
        if top_label == 'makes a central argument':
            points = 5
            reasoning.append({"type": "claim", "points": points, "text": "New Claim Identified."})
        elif top_label == 'provides supporting evidence':
            points = 3
            reasoning.append({"type": "evidence", "points": points, "text": "Supporting Evidence Provided."})
        total_points += points

        # --- 2. Relevance Scoring ---
        message_embedding = self._get_embedding(message)
        similarity = util.cos_sim(self.topic_embedding, message_embedding).item()

        points = 0
        if similarity >= self.SIMILARITY_THRESHOLD_RELEVANT:
            points = 1
            reasoning.append({"type": "relevance", "points": points, "text": f"Highly relevant to topic (Similarity: {similarity:.2f})."})
        elif similarity < self.SIMILARITY_THRESHOLD_OFF_TOPIC:
            points = -4
            reasoning.append({"type": "relevance", "points": points, "text": f"Off-topic or irrelevant (Similarity: {similarity:.2f})."})
        total_points += points

        # --- 3. Fallacy & Toxicity Detection ---
        toxicity_result = self.toxicity_classifier(message)[0]
        if toxicity_result['label'] == 'toxic' and toxicity_result['score'] > 0.8:
            points = -7
            reasoning.append({"type": "fallacy", "points": points, "text": "Detected potential ad hominem or toxic language."})
            total_points += points
            
        analysis_result = {
            "participant_id": participant_id,
            "message": message,
            "total_points": total_points,
            "reasoning": reasoning
        }
        
        self.state.update_state(participant_id, analysis_result)
        
        return analysis_result

    def trigger_judge_analysis(self, participant_id: str) -> dict:
        """
        Simulates a call to a powerful, slower "Judge" LLM (e.g., Gemini).
        This function would contain the API call to a service like Google AI Platform.
        It uses the entire debate history for deep, contextual analysis.
        
        Args:
            participant_id (str): The participant whose turn just ended.
            
        Returns:
            dict: A simulated analysis from the Judge AI.
        """
        print(f"\n--- TRIGGERING JUDGE AI FOR {participant_id.upper()} ---")
        # In a production system, you would construct a detailed prompt here,
        # including the full chat history from self.state, and send it to an LLM API.
        
        # Simulating LLM analysis
        points = np.random.randint(-3, 8) # Random points from -3 to +7
        reasoning_options = [
            "Strong logical consistency across recent arguments.",
            "Effectively rebutted opponent's previous claim.",
            "Failed to provide sufficient evidence for a major claim.",
            "Showed a logical contradiction with an earlier point.",
            "Excellent use of rhetorical questions to challenge the opponent."
        ]
        reasoning_text = np.random.choice(reasoning_options)
        
        judge_result = {
            "participant_id": participant_id,
            "total_points": points,
            "reasoning": [{"type": "judge", "points": points, "text": f"JUDGE AI ASSESSMENT: {reasoning_text}"}]
        }

        # Update state directly with Judge's score
        self.state.participants[participant_id]['score'] += judge_result['total_points']
        
        print(f"--- JUDGE AI ANALYSIS COMPLETE ---")
        return judge_result


# --- Main Execution Block (Example Usage) ---
if __name__ == "__main__":
    DEBATE_TOPIC = "Artificial Intelligence will create more jobs than it eliminates."
    
    # 1. Initialize the analyzer (this will take time to download models on first run)
    analyzer = DebateAnalyzer(topic=DEBATE_TOPIC)

    # 2. Simulate a debate
    debate_turns = [
        ("p1", "AI will undoubtedly be a net job creator by fostering new industries, such as AI development, data science, and robotics maintenance."),
        ("p2", "That's a naive view. The automation of routine tasks in manufacturing and administration will lead to mass unemployment for low-skilled workers."),
        ("p1", "Your argument ignores historical precedent. The industrial revolution also displaced workers, but ultimately created far more roles than it destroyed."),
        ("p2", "You are completely wrong and don't understand economics. This time it's different; AI is replacing cognitive labor, not just manual labor."),
        ("p1", "A recent study from MIT actually supports my point, showing that for every job lost to automation, 1.5 new roles are created in related technology sectors."),
        ("p2", "I think dogs are better than cats."),
    ]
    
    print("\n\n--- STARTING DEBATE SIMULATION ---\n")

    for participant, turn in debate_turns:
        print(f"--- Turn: {participant.upper()} ---\nMessage: '{turn}'")
        
        # Analyze the message
        result = analyzer.analyze_message(participant, turn)
        
        print("\n[Real-time Analysis]:")
        for reason in result['reasoning']:
            print(f"  - {reason['text']} ({reason['points']:+d} pts)")
        print(f"Total points for this turn: {result['total_points']:+d}")
        print(f"New score for {participant.upper()}: {analyzer.state.get_participant_state(participant)['score']}")
        print("-" * 20)

        # Check if the Judge AI should be triggered
        if analyzer.state.get_participant_state(participant)['turns'] % DebateAnalyzer.JUDGE_TRIGGER_TURNS == 0:
            judge_feedback = analyzer.trigger_judge_analysis(participant)
            print("\n[Judge AI Feedback]:")
            print(f"  - {judge_feedback['reasoning'][0]['text']} ({judge_feedback['total_points']:+d} pts)")
            print(f"Updated score for {participant.upper()} after Judge: {analyzer.state.get_participant_state(participant)['score']}")
            print("-" * 20)

    print("\n\n--- FINAL DEBATE STATE ---")
    import json
    print(json.dumps(analyzer.state.get_full_state(), indent=2))
