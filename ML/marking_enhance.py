import torch
import numpy as np
import asyncio
import json
import pickle
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Set
from collections import defaultdict
from dataclasses import dataclass, asdict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
import uvicorn
from transformers import pipeline
from sentence_transformers import SentenceTransformer, util

@dataclass
class PerformanceMetrics:
    """Stores detailed performance metrics for debate analysis."""
    accuracy: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    confusion_matrix: Optional[List] = None
    inference_time_ms: float = 0.0
    model_cache_hit_rate: float = 0.0
    
    def to_dict(self) -> dict:
        return asdict(self)

class EmbeddingCache:
    
    def __init__(self, cache_dir: str = "./model_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self.memory_cache = {}
        self.hit_count = 0
        self.miss_count = 0
        self._load_disk_cache()
    
    def _load_disk_cache(self):
        """Load cached embeddings from disk."""
        cache_file = self.cache_dir / "embeddings.pkl"
        if cache_file.exists():
            try:
                with open(cache_file, 'rb') as f:
                    self.memory_cache = pickle.load(f)
                print(f"[CACHE] Loaded {len(self.memory_cache)} embeddings from disk.")
            except Exception as e:
                print(f"[CACHE] Error loading disk cache: {e}")
    
    def _save_disk_cache(self):
        """Persist cache to disk."""
        try:
            cache_file = self.cache_dir / "embeddings.pkl"
            with open(cache_file, 'wb') as f:
                pickle.dump(self.memory_cache, f)
        except Exception as e:
            print(f"[CACHE] Error saving disk cache: {e}")
    
    def get(self, text: str):
        """Retrieve embedding from cache."""
        text_hash = hash(text)
        if text_hash in self.memory_cache:
            self.hit_count += 1
            return self.memory_cache[text_hash]
        self.miss_count += 1
        return None
    
    def set(self, text: str, embedding):
        """Store embedding in cache."""
        text_hash = hash(text)
        self.memory_cache[text_hash] = embedding
    
    def get_hit_rate(self) -> float:
        total = self.hit_count + self.miss_count
        return (self.hit_count / total * 100) if total > 0 else 0.0
    
    def save(self):
        """Persist cache to disk."""
        self._save_disk_cache()

class DebateState:
    """Manages debate state with advanced metrics tracking."""
    
    def __init__(self, topic: str):
        self.topic = topic
        self.participants = {
            "p1": {
                "score": 0,
                "turns": 0,
                "history": [],
                "claims": [],
                "evidence": [],
                "fallacies": 0,
                "relevance_scores": [],
                "toxicity_scores": []
            },
            "p2": {
                "score": 0,
                "turns": 0,
                "history": [],
                "claims": [],
                "evidence": [],
                "fallacies": 0,
                "relevance_scores": [],
                "toxicity_scores": []
            }
        }
        self.all_analyses = []
        self.metrics = {
            "p1": PerformanceMetrics(),
            "p2": PerformanceMetrics()
        }
        self.inference_times = defaultdict(list)
        print("[STATE] DebateState initialized.")
    
    def update_state(self, participant_id: str, analysis_result: dict, inference_time: float):
        """Update state with new analysis and timing info."""
        p_state = self.participants[participant_id]
        p_state["score"] += analysis_result["total_points"]
        p_state["history"].append(analysis_result["message"])
        p_state["turns"] += 1
        p_state["relevance_scores"].append(analysis_result.get("relevance_score", 0))
        p_state["toxicity_scores"].append(analysis_result.get("toxicity_score", 0))
        
        for reason in analysis_result["reasoning"]:
            if reason["type"] == "claim":
                p_state["claims"].append(analysis_result["message"])
            elif reason["type"] == "evidence":
                p_state["evidence"].append(analysis_result["message"])
            elif reason["type"] == "fallacy":
                p_state["fallacies"] += 1
        
        self.all_analyses.append(analysis_result)
        self.inference_times[participant_id].append(inference_time)
    
    def get_full_state(self) -> dict:
        return {
            "topic": self.topic,
            "participants": self.participants,
            "metrics": {k: v.to_dict() for k, v in self.metrics.items()},
            "timestamp": datetime.now().isoformat()
        }

class AdvancedDebateAnalyzer:
    """Production-grade debate analyzer with caching and advanced models."""
    
    # Configuration
    SIMILARITY_THRESHOLD_RELEVANT = 0.65
    SIMILARITY_THRESHOLD_OFF_TOPIC = 0.35
    
    def __init__(self, topic: str, use_gpu: bool = True, model_cache_dir: str = "./model_cache"):
        print("[INIT] Initializing AdvancedDebateAnalyzer...")
        
        self.device = 0 if (torch.cuda.is_available() and use_gpu) else -1
        self.device_name = 'GPU' if self.device == 0 else 'CPU'
        print(f"[INIT] Using device: {self.device_name}")
        
        self.embedding_cache = EmbeddingCache(model_cache_dir)
        self.model_cache_dir = Path(model_cache_dir)
        self.model_cache_dir.mkdir(exist_ok=True)
        
        # Initialize state BEFORE loading models
        self.state = DebateState(topic)
        
        # Load models with caching
        print("[INIT] Loading models...")
        self._load_models()
        
        # Create topic embedding AFTER models are loaded
        self.topic_embedding = self._get_embedding(topic)
        
        self.analysis_results = []
        
        print("[INIT] AdvancedDebateAnalyzer initialized successfully.\n")
    
    def _load_models(self):
        """Load advanced models with optimizations."""
        
        # 1. BART for Zero-shot Classification
        print("[MODELS] Loading facebook/bart-large-mnli for argument mining...")
        try:
            self.nli_classifier = pipeline(
                "zero-shot-classification",
                model="facebook/bart-large-mnli",
                device=self.device
            )
            print("[MODELS] ✓ BART NLI model loaded successfully")
        except Exception as e:
            print(f"[MODELS] ERROR loading BART: {e}")
            self.nli_classifier = pipeline(
                "zero-shot-classification",
                model="roberta-large-mnli",
                device=self.device
            )
        
        # 2. Sentence Transformer
        print("[MODELS] Loading all-mpnet-base-v2 for semantic similarity...")
        try:
            self.similarity_model = SentenceTransformer(
                'all-mpnet-base-v2',
                device='cuda' if self.device == 0 else 'cpu'
            )
            self.similarity_model.max_seq_length = 256
            print("[MODELS] ✓ Sentence Transformer loaded successfully")
        except Exception as e:
            print(f"[MODELS] ERROR: {e}")
            raise
        
        # 3. Toxic-BERT
        print("[MODELS] Loading unitary/toxic-bert for toxicity detection...")
        try:
            self.toxicity_classifier = pipeline(
                "text-classification",
                model="unitary/toxic-bert",
                device=self.device
            )
            print("[MODELS] ✓ Toxicity model loaded successfully")
        except Exception as e:
            print(f"[MODELS] ERROR: {e}")
            self.toxicity_classifier = pipeline(
                "text-classification",
                model="distilbert-base-uncased-finetuned-sst-2-english",
                device=self.device
            )
    
    def _get_embedding(self, text: str):
        """Get embedding with caching."""
        cached = self.embedding_cache.get(text)
        if cached is not None:
            return cached
        
        embedding = self.similarity_model.encode(
            text,
            convert_to_tensor=False,
            show_progress_bar=False
        )
        self.embedding_cache.set(text, embedding)
        return embedding
    
    def analyze_message(self, participant_id: str, message: str) -> dict:
        """Perform real-time analysis with timing."""
        start_time = time.time()
        
        total_points = 0
        reasoning = []
        
        # 1. ARGUMENT MINING
        candidate_labels = [
            'makes a central claim or thesis',
            'provides supporting evidence or data',
            'rebutts opponent argument',
            'is conversational or filler content'
        ]
        try:
            nli_result = self.nli_classifier(message, candidate_labels, multi_label=False)
            top_label = nli_result['labels'][0]
            confidence = nli_result['scores'][0]
        except Exception as e:
            print(f"[ERROR] NLI classification failed: {e}")
            nli_result = {'labels': ['is conversational or filler content'], 'scores': [0.5]}
            top_label = nli_result['labels'][0]
            confidence = nli_result['scores'][0]
        
        points = 0
        claim_type = None
        if 'central claim' in top_label and confidence > 0.7:
            points = 5
            claim_type = 'claim'
            reasoning.append({
                "type": "claim",
                "points": points,
                "text": f"Central claim identified (confidence: {confidence:.2f})"
            })
        elif 'evidence' in top_label and confidence > 0.65:
            points = 3
            claim_type = 'evidence'
            reasoning.append({
                "type": "evidence",
                "points": points,
                "text": f"Supporting evidence provided (confidence: {confidence:.2f})"
            })
        elif 'rebutts' in top_label and confidence > 0.65:
            points = 4
            claim_type = 'rebuttal'
            reasoning.append({
                "type": "rebuttal",
                "points": points,
                "text": f"Effective rebuttal detected (confidence: {confidence:.2f})"
            })
        total_points += points
        
        # 2. RELEVANCE SCORING
        try:
            message_embedding = self._get_embedding(message)
            similarity = float(util.cos_sim(self.state.topic_embedding, message_embedding).item())
        except Exception as e:
            print(f"[ERROR] Embedding failed: {e}")
            similarity = 0.5
        
        points = 0
        if similarity >= self.SIMILARITY_THRESHOLD_RELEVANT:
            points = 2
            reasoning.append({
                "type": "relevance",
                "points": points,
                "text": f"Highly relevant to topic (similarity: {similarity:.3f})"
            })
        elif similarity < self.SIMILARITY_THRESHOLD_OFF_TOPIC:
            points = -5
            reasoning.append({
                "type": "relevance",
                "points": points,
                "text": f"Off-topic or irrelevant (similarity: {similarity:.3f})"
            })
        else:
            points = 0
            reasoning.append({
                "type": "relevance",
                "points": points,
                "text": f"Moderately relevant to topic (similarity: {similarity:.3f})"
            })
        total_points += points
        
        # 3. TOXICITY & FALLACY DETECTION
        try:
            toxicity_result = self.toxicity_classifier(message[:512])[0]
            toxicity_score = float(toxicity_result['score'])
        except Exception as e:
            print(f"[ERROR] Toxicity detection failed: {e}")
            toxicity_score = 0.0
        
        points = 0
        if toxicity_score > 0.85:
            points = -8
            reasoning.append({
                "type": "fallacy",
                "points": points,
                "text": f"Ad hominem or toxic language detected (score: {toxicity_score:.2f})"
            })
        elif toxicity_score > 0.6:
            points = -3
            reasoning.append({
                "type": "fallacy",
                "points": points,
                "text": f"Potentially aggressive tone (score: {toxicity_score:.2f})"
            })
        total_points += points
        
        # 4. ARGUMENT LENGTH & QUALITY
        word_count = len(message.split())
        if 15 <= word_count <= 200:
            points = 1
            reasoning.append({
                "type": "quality",
                "points": points,
                "text": f"Well-structured argument ({word_count} words)"
            })
            total_points += points
        elif word_count < 5:
            points = -2
            reasoning.append({
                "type": "quality",
                "points": points,
                "text": f"Argument too brief ({word_count} words)"
            })
            total_points += points
        
        inference_time = (time.time() - start_time) * 1000
        
        analysis_result = {
            "participant_id": participant_id,
            "message": message,
            "total_points": total_points,
            "reasoning": reasoning,
            "relevance_score": similarity,
            "toxicity_score": toxicity_score,
            "claim_type": claim_type,
            "inference_time_ms": inference_time
        }
        
        self.state.update_state(participant_id, analysis_result, inference_time)
        self.analysis_results.append(analysis_result)
        
        return analysis_result
    
    def get_cache_stats(self) -> dict:
        """Get embedding cache statistics."""
        return {
            "cache_size": len(self.embedding_cache.memory_cache),
            "hit_count": self.embedding_cache.hit_count,
            "miss_count": self.embedding_cache.miss_count,
            "hit_rate_percent": self.embedding_cache.get_hit_rate()
        }
    
    def save_models(self):
        """Save loaded models for faster future initialization."""
        self.embedding_cache.save()
        print("[SAVE] Models and cache persisted to disk.")
    
    def get_performance_report(self) -> dict:
        """Generate comprehensive performance report."""
        report = {
            "debate_topic": self.state.topic,
            "total_messages_analyzed": len(self.analysis_results),
            "participants": {},
            "cache_stats": self.get_cache_stats(),
            "system": {
                "device": self.device_name,
                "cuda_available": torch.cuda.is_available()
            }
        }
        
        for pid in ["p1", "p2"]:
            p_data = self.state.participants[pid]
            avg_inference_time = np.mean(self.state.inference_times[pid]) if self.state.inference_times[pid] else 0
            
            report["participants"][pid] = {
                "final_score": p_data["score"],
                "total_turns": p_data["turns"],
                "claims_made": len(p_data["claims"]),
                "evidence_provided": len(p_data["evidence"]),
                "fallacies_detected": p_data["fallacies"],
                "avg_relevance_score": float(np.mean(p_data["relevance_scores"])) if p_data["relevance_scores"] else 0.0,
                "avg_toxicity_score": float(np.mean(p_data["toxicity_scores"])) if p_data["toxicity_scores"] else 0.0,
                "avg_inference_time_ms": float(avg_inference_time),
                "metrics": self.state.metrics[pid].to_dict()
            }
        
        return report

app = FastAPI(title="Debate Scoring System", version="1.0.0")

analyzer = None
connected_clients: Set[WebSocket] = set()

@app.on_event("startup")
async def startup_event():
    """Initialize analyzer on startup."""
    global analyzer
    print("\n" + "="*70)
    print("STARTING DEBATE SCORING SERVER")
    print("="*70 + "\n")
    
    analyzer = AdvancedDebateAnalyzer(
        topic="Artificial Intelligence will create more jobs than it eliminates"
    )
    print("\n[SERVER] Ready to accept WebSocket connections at ws://localhost:8000/ws")

@app.on_event("shutdown")
async def shutdown_event():
    """Save cache on shutdown."""
    if analyzer:
        analyzer.save_models()

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "device": analyzer.device_name if analyzer else "not_initialized",
        "cache_stats": analyzer.get_cache_stats() if analyzer else {}
    }

@app.get("/stats")
async def get_stats():
    """Get current debate statistics."""
    if not analyzer:
        return {"error": "Analyzer not initialized"}
    return analyzer.get_performance_report()

@app.websocket("/ws/{debate_id}")
async def websocket_endpoint(websocket: WebSocket, debate_id: str):
    """WebSocket endpoint for real-time debate scoring."""
    await websocket.accept()
    connected_clients.add(websocket)
    print(f"[WS] Client connected. Total clients: {len(connected_clients)}")
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            
            participant_id = data.get("participant_id")
            message_text = data.get("message")
            
            if not participant_id or not message_text:
                await websocket.send_json({"error": "Missing participant_id or message"})
                continue
            
            # Analyze the message
            analysis = analyzer.analyze_message(participant_id, message_text)
            
            # Prepare response
            response = {
                "debate_id": debate_id,
                "analysis": {
                    "participant_id": participant_id,
                    "points_awarded": analysis["total_points"],
                    "reasoning": analysis["reasoning"],
                    "inference_time_ms": analysis["inference_time_ms"],
                    "relevance_score": float(analysis["relevance_score"]),
                    "toxicity_score": float(analysis["toxicity_score"])
                },
                "current_state": {
                    "p1_score": analyzer.state.participants["p1"]["score"],
                    "p2_score": analyzer.state.participants["p2"]["score"],
                    "p1_turns": analyzer.state.participants["p1"]["turns"],
                    "p2_turns": analyzer.state.participants["p2"]["turns"]
                },
                "timestamp": datetime.now().isoformat()
            }
            
            print(f"[WS] {participant_id.upper()} → Points: {analysis['total_points']:+d}, Total: P1={analyzer.state.participants['p1']['score']} P2={analyzer.state.participants['p2']['score']}")
            
            # Broadcast to all connected clients
            disconnected = set()
            for client in connected_clients:
                try:
                    await client.send_json(response)
                except Exception as e:
                    print(f"[WS] Error sending to client: {e}")
                    disconnected.add(client)
            
            connected_clients.difference_update(disconnected)
    
    except WebSocketDisconnect:
        print(f"[WS] Client disconnected. Remaining clients: {len(connected_clients) - 1}")
        connected_clients.discard(websocket)
    except Exception as e:
        print(f"[WS] Error: {e}")
        connected_clients.discard(websocket)
    finally:
        connected_clients.discard(websocket)


# ============================================================================
# MAIN EXECUTION
# ============================================================================
if __name__ == "__main__":
    print("\n" + "="*70)
    print("DEBATE SCORING SYSTEM - FASTAPI WEBSOCKET SERVER")
    print("="*70)
    print("\n[INFO] Server will start on http://localhost:8000")
    print("[INFO] WebSocket available at ws://localhost:8000/ws")
    print("[INFO] Health check at http://localhost:8000/health")
    print("[INFO] Stats endpoint at http://localhost:8000/stats")
    print("\n")
    
    # Run uvicorn server
    uvicorn.run(
        "marking_enhance:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )