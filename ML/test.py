import asyncio
import json
import websockets
import random
from datetime import datetime
from typing import List, Dict

class DebateTestClient:
    """Test client for sending continuous debate messages with true simultaneous communication."""
    
    def __init__(self, base_uri: str = "ws://localhost:8000/ws"):
        self.all_responses = []
        self.debate_id = "debate_001"
        self.uri = f"{base_uri}/{self.debate_id}"
        self.message_queue = asyncio.Queue()
        
        # Debate turn structure - alternating participants
        self.debate_turns = [
            {"participant": "p1", "message": "AI will undoubtedly create more jobs by fostering new industries like AI development, data science, and robotics maintenance."},
            {"participant": "p2", "message": "That's naive. Automation will cause mass unemployment for low-skilled workers in manufacturing and administration."},
            {"participant": "p1", "message": "Historical precedent shows the Industrial Revolution displaced workers but created far more roles than it destroyed."},
            {"participant": "p2", "message": "You're completely wrong! AI is replacing cognitive labor, not just manual work. This time is different!"},
            {"participant": "p1", "message": "Recent MIT research shows for every job lost to automation, 1.5 new roles emerge in related tech sectors."},
            {"participant": "p2", "message": "Those predictions ignore transition costs and displaced workers without retraining opportunities."},
            {"participant": "p1", "message": "Studies from McKinsey predict 400 million jobs will be created globally by 2030 due to AI."},
            {"participant": "p2", "message": "The speed of AI advancement is unprecedented. Workers cannot retrain fast enough."},
            {"participant": "p1", "message": "The technology sector alone is growing exponentially with AI creating demand for specialists."},
            {"participant": "p2", "message": "Real wages have stagnated despite automation gains. Workers don't benefit from productivity increases."}
        ]
    
    async def send_with_delay(self, ws, turn_num: int, delay: float):
        """Send a message after specified delay."""
        await asyncio.sleep(delay)
        
        turn = self.debate_turns[turn_num]
        payload = {
            "participant_id": turn["participant"],
            "message": turn["message"],
        }
        
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        participant = turn["participant"].upper()
        msg_preview = turn["message"][:55] + "..." if len(turn["message"]) > 55 else turn["message"]
        
        print(f"\n[{timestamp}] SEND → {participant}: '{msg_preview}'")
        await ws.send(json.dumps(payload))
    
    async def receive_and_display(self, ws, expected_count: int):
        """Receive responses and display them immediately."""
        received = 0
        
        while received < expected_count:
            try:
                response = await asyncio.wait_for(ws.recv(), timeout=15.0)
                data = json.loads(response)
                self.all_responses.append(data)
                
                timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                participant = data['analysis']['participant_id'].upper()
                points = data['analysis']['points_awarded']
                relevance = data['analysis']['relevance_score']
                toxicity = data['analysis']['toxicity_score']
                inference = data['analysis']['inference_time_ms']
                
                p1_score = data['current_state']['p1_score']
                p2_score = data['current_state']['p2_score']
                
                print(f"[{timestamp}] RECV ← {participant}: +{points:+d}pts | Relevance: {relevance:.3f} | Toxicity: {toxicity:.3f} | Inference: {inference:.2f}ms")
                print(f"             Scores: P1={p1_score} P2={p2_score}")
                
                # Print reasoning
                for reason in data['analysis']['reasoning']:
                    reason_text = reason['text']
                    reason_points = reason['points']
                    print(f"             → {reason_text} ({reason_points:+d}pts)")
                
                received += 1
                
            except asyncio.TimeoutError:
                print(f"[ERROR] Timeout waiting for response #{received + 1}")
                break
    
    async def run_simultaneous_debate(self):
        """Run debate with truly simultaneous send/receive pattern."""
        print("\n" + "="*90)
        print("DEBATE SCORING WEBSOCKET - SIMULTANEOUS CONVERSATION TEST")
        print("="*90)
        print(f"\n[INFO] Connecting to {self.uri}")
        print("[INFO] Messages sent at 1-4 second intervals (staggered conversation)")
        print("[INFO] Total turns: 10 (P1 and P2 alternating)")
        print("[INFO] Both sends and receives will happen simultaneously\n")
        
        try:
            async with websockets.connect(self.uri) as ws:
                print(f"[SUCCESS] Connected to WebSocket server\n")
                print("="*90)
                print("LIVE DEBATE CONVERSATION")
                print("="*90)
                
                # Create send tasks with staggered delays (1-4 seconds between each turn)
                send_tasks = []
                for i, turn in enumerate(self.debate_turns):
                    # Each message is delayed 1-4 seconds from the previous one
                    delay = i * random.uniform(1, 4)
                    task = asyncio.create_task(self.send_with_delay(ws, i, delay))
                    send_tasks.append(task)
                
                # Concurrently receive all responses
                receive_task = asyncio.create_task(
                    self.receive_and_display(ws, len(self.debate_turns))
                )
                
                # Run both sending and receiving concurrently
                await asyncio.gather(
                    asyncio.gather(*send_tasks),
                    receive_task
                )
                
                # Give server time to process last message
                await asyncio.sleep(0.5)
                
                # Print comprehensive analysis
                await self.print_final_analysis()
                
        except Exception as e:
            print(f"\n[ERROR] Connection failed: {e}")
            print("[INFO] Make sure the server is running: python marking_enhance.py")
    
    async def print_final_analysis(self):
        """Print comprehensive final analysis."""
        if not self.all_responses:
            print("[ERROR] No responses received")
            return
        
        print("\n" + "="*90)
        print("COMPREHENSIVE DEBATE ANALYSIS REPORT")
        print("="*90)
        
        # Separate by participant
        p1_analyses = [r for r in self.all_responses if r['analysis']['participant_id'] == 'p1']
        p2_analyses = [r for r in self.all_responses if r['analysis']['participant_id'] == 'p2']
        
        def calc_stats(analyses):
            if not analyses:
                return {}
            
            points_list = [a['analysis']['points_awarded'] for a in analyses]
            relevance_list = [a['analysis']['relevance_score'] for a in analyses]
            toxicity_list = [a['analysis']['toxicity_score'] for a in analyses]
            inference_times = [a['analysis']['inference_time_ms'] for a in analyses]
            
            return {
                "total_messages": len(analyses),
                "total_points": sum(points_list),
                "avg_points": sum(points_list) / len(analyses),
                "max_points": max(points_list),
                "min_points": min(points_list),
                "avg_relevance": sum(relevance_list) / len(analyses),
                "avg_toxicity": sum(toxicity_list) / len(analyses),
                "avg_inference_ms": sum(inference_times) / len(analyses),
                "min_inference_ms": min(inference_times),
                "max_inference_ms": max(inference_times)
            }
        
        p1_stats = calc_stats(p1_analyses)
        p2_stats = calc_stats(p2_analyses)
        
        # P1 Summary
        print("\n" + "-"*90)
        print("PARTICIPANT 1 (P1) - PERFORMANCE METRICS")
        print("-"*90)
        if p1_stats:
            print(f"  Messages Analyzed:           {p1_stats['total_messages']}")
            print(f"  Total Score:                 {p1_stats['total_points']:+d} points")
            print(f"  Average Points per Message:  {p1_stats['avg_points']:+.2f}")
            print(f"  Score Range:                 [{p1_stats['min_points']:+d} ... {p1_stats['max_points']:+d}]")
            print(f"  Relevance Quality:           {p1_stats['avg_relevance']:.3f} (avg)")
            print(f"  Toxicity Level:              {p1_stats['avg_toxicity']:.3f} (avg)")
            print(f"  Inference Speed:             {p1_stats['avg_inference_ms']:.2f}ms (avg)")
            print(f"  Speed Range:                 [{p1_stats['min_inference_ms']:.2f}ms ... {p1_stats['max_inference_ms']:.2f}ms]")
        
        # P2 Summary
        print("\n" + "-"*90)
        print("PARTICIPANT 2 (P2) - PERFORMANCE METRICS")
        print("-"*90)
        if p2_stats:
            print(f"  Messages Analyzed:           {p2_stats['total_messages']}")
            print(f"  Total Score:                 {p2_stats['total_points']:+d} points")
            print(f"  Average Points per Message:  {p2_stats['avg_points']:+.2f}")
            print(f"  Score Range:                 [{p2_stats['min_points']:+d} ... {p2_stats['max_points']:+d}]")
            print(f"  Relevance Quality:           {p2_stats['avg_relevance']:.3f} (avg)")
            print(f"  Toxicity Level:              {p2_stats['avg_toxicity']:.3f} (avg)")
            print(f"  Inference Speed:             {p2_stats['avg_inference_ms']:.2f}ms (avg)")
            print(f"  Speed Range:                 [{p2_stats['min_inference_ms']:.2f}ms ... {p2_stats['max_inference_ms']:.2f}ms]")
        
        # Final Winner
        print("\n" + "-"*90)
        print("FINAL RESULTS")
        print("-"*90)
        p1_total = self.all_responses[-1]['current_state']['p1_score']
        p2_total = self.all_responses[-1]['current_state']['p2_score']
        
        print(f"  P1 Final Score:   {p1_total} points")
        print(f"  P2 Final Score:   {p2_total} points")
        
        if p1_total > p2_total:
            diff = p1_total - p2_total
            print(f"\n  WINNER: P1 (Lead by {diff:+d} points)")
            print(f"  Win Rate: {(p1_total / (p1_total + p2_total) * 100):.1f}%")
        elif p2_total > p1_total:
            diff = p2_total - p1_total
            print(f"\n  WINNER: P2 (Lead by {diff:+d} points)")
            print(f"  Win Rate: {(p2_total / (p1_total + p2_total) * 100):.1f}%")
        else:
            print(f"\n  RESULT: TIE at {p1_total} points each")
            print(f"  Win Rate: 50% each")
        
        # Turn-by-turn breakdown
        print("\n" + "-"*90)
        print("TURN-BY-TURN BREAKDOWN")
        print("-"*90)
        
        for i, response in enumerate(self.all_responses, 1):
            analysis = response['analysis']
            participant = analysis['participant_id'].upper()
            points = analysis['points_awarded']
            
            print(f"\n  Turn {i}: {participant}")
            print(f"    Points: {points:+d} | Relevance: {analysis['relevance_score']:.3f} | Toxicity: {analysis['toxicity_score']:.3f}")
            print(f"    Reasoning:")
            for reason in analysis['reasoning']:
                print(f"      • {reason['text']} ({reason['points']:+d}pts)")
        
        print("\n" + "="*90)
        print("ANALYSIS COMPLETE")
        print("="*90 + "\n")


# ============================================================================
# MAIN EXECUTION
# ============================================================================
async def main():
    """Main execution."""
    client = DebateTestClient(base_uri="ws://localhost:8000/ws")
    await client.run_simultaneous_debate()


if __name__ == "__main__":
    asyncio.run(main())