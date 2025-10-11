import sys
import os
import asyncio
import logging
from datetime import datetime

# Add parent directory to path to import from Backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from ai.rag import ConversationRAG

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


# ==================== SIMPLE TEST SUITE (No pytest required) ====================

async def run_simple_tests():
    """Run tests manually without pytest."""
    print("\n" + "="*70)
    print(" RAG CONTEXT MEMORY - SIMPLE TEST SUITE")
    print("="*70)
    
    total_tests = 0
    passed_tests = 0
    failed_tests = 0
    
    # Test 1: Basic Memory
    print("\n[TEST 1] Basic Context Memory")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        print("Adding messages:")
        print("  User: 'My name is Alice and I live in Mumbai'")
        await rag.add_message("user", "My name is Alice and I live in Mumbai")
        
        print("  Assistant: 'Nice to meet you, Alice from Mumbai!'")
        await rag.add_message("assistant", "Nice to meet you, Alice from Mumbai!")
        
        print("  User: 'What's my name?'")
        
        context = await rag.get_context(query="user's name", n_results=3)
        print(f"\n📋 Retrieved Context:\n{context}")
        
        if "Alice" in context and "Mumbai" in context:
            print("\n✅ PASSED: Remembers name and location")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Doesn't remember information")
            failed_tests += 1
        
        await rag.clear_session()
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 2: Multi-turn Conversation
    print("\n\n[TEST 2] Multi-Turn Conversation Memory")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        turns = [
            ("user", "Should AI replace teachers?"),
            ("assistant", "AI can assist but not replace human teachers."),
            ("user", "Why not?"),
            ("assistant", "Teachers provide emotional support and adaptability."),
        ]
        
        print("Conversation:")
        for role, content in turns:
            await rag.add_message(role, content)
            print(f"  {role.upper()}: {content}")
        
        print("\n  USER: What was my original question?")
        context = await rag.get_context(query="original question", n_results=4)
        print(f"\n📋 Retrieved Context:\n{context}")
        
        if ("AI" in context or "ai" in context) and ("teacher" in context.lower()):
            print("\n✅ PASSED: Remembers conversation topic")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Lost conversation context")
            failed_tests += 1
        
        await rag.clear_session()
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 3: Relevant Context Retrieval
    print("\n\n[TEST 3] Relevant Context Retrieval")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=10)
        
        print("Adding diverse messages:")
        messages = [
            ("user", "I work as a software engineer"),
            ("assistant", "That's a great profession!"),
            ("user", "I have a dog named Max"),
            ("assistant", "Dogs are wonderful pets!"),
            ("user", "I enjoy Python programming"),
            ("assistant", "Python is very versatile!")
        ]
        
        for role, content in messages:
            await rag.add_message(role, content)
            print(f"  {role.upper()}: {content}")
        
        print("\n🔍 Query: 'Tell me about programming'")
        context = await rag.get_context(query="Tell me about programming", n_results=3)
        print(f"\n📋 Retrieved Context:\n{context}")
        
        has_relevant = "software" in context.lower() or "python" in context.lower() or "programming" in context.lower()
        
        if has_relevant:
            print("\n✅ PASSED: Retrieved programming-related context")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Didn't retrieve relevant context")
            failed_tests += 1
        
        await rag.clear_session()
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 4: Message Limit Enforcement
    print("\n\n[TEST 4] Message Limit Enforcement")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        print(f"Max messages setting: {rag.max_messages}")
        print("Adding 12 messages (6 user + 6 assistant)...")
        
        for i in range(6):
            await rag.add_message("user", f"User message number {i}")
            await rag.add_message("assistant", f"Assistant response number {i}")
        
        context = await rag.get_context(n_results=20)
        message_count = context.count("USER:") + context.count("ASSISTANT:")
        
        print(f"\n📊 Messages in context: {message_count}")
        print(f"📊 Expected limit: {rag.max_messages * 2}")
        
        if message_count <= rag.max_messages * 2:
            print(f"\n✅ PASSED: Properly limited to {message_count}/{rag.max_messages * 2} messages")
            passed_tests += 1
        else:
            print(f"\n❌ FAILED: Exceeded limit ({message_count} > {rag.max_messages * 2})")
            failed_tests += 1
        
        await rag.clear_session()
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 5: Session Clear
    print("\n\n[TEST 5] Session Clear Functionality")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        print("Adding messages:")
        await rag.add_message("user", "Remember this important fact")
        await rag.add_message("assistant", "I'll remember it")
        print("  User: 'Remember this important fact'")
        print("  Assistant: 'I'll remember it'")
        
        print("\n🧹 Clearing session...")
        await rag.clear_session()
        
        context = await rag.get_context(n_results=5)
        print(f"📋 Context after clear: '{context}'")
        
        if context == "" or len(context) < 10:
            print("\n✅ PASSED: Session properly cleared")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Session not cleared properly")
            failed_tests += 1
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 6: Cache Functionality
    print("\n\n[TEST 6] Response Caching")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        prompt = "What is climate change?"
        response = "Climate change refers to long-term shifts in temperatures."
        model = "llama3.2:latest"
        
        print(f"Caching prompt: '{prompt}'")
        await rag.add_to_cache(prompt, response, model)
        
        print("Checking cache with same prompt...")
        cached = await rag.check_cache(prompt, model, similarity_threshold=0.95)
        
        if cached and cached.get('cached'):
            print(f"📋 Cached response: {cached['response'][:60]}...")
            print(f"📊 Similarity: {cached.get('similarity', 0):.2f}")
            print("\n✅ PASSED: Cache hit successful")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Cache miss when hit expected")
            failed_tests += 1
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 7: API Session Isolation
    print("\n\n[TEST 7] API Session Isolation")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        print("Creating two separate sessions:")
        print("  Session 1: 'I love Python'")
        await rag.add_api_message("user1", "user", "I love Python", "llama3.2")
        
        print("  Session 2: 'I love Java'")
        await rag.add_api_message("user2", "user", "I love Java", "llama3.2")
        
        ctx1 = await rag.get_api_context("user1", n_results=5)
        ctx2 = await rag.get_api_context("user2", n_results=5)
        
        print(f"\n📋 Session 1 context: {ctx1}")
        print(f"📋 Session 2 context: {ctx2}")
        
        isolated = ("Python" in ctx1 and "Python" not in ctx2 and 
                   "Java" in ctx2 and "Java" not in ctx1)
        
        if isolated:
            print("\n✅ PASSED: Sessions are properly isolated")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Session leakage detected")
            failed_tests += 1
        
        await rag.clear_api_session("user1")
        await rag.clear_api_session("user2")
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Test 8: Empty Context Handling
    print("\n\n[TEST 8] Empty Context Handling")
    print("-" * 70)
    total_tests += 1
    
    try:
        rag = ConversationRAG(max_messages=5)
        
        print("Querying context without adding any messages...")
        context = await rag.get_context(query="anything", n_results=5)
        
        print(f"📋 Context: '{context}'")
        
        if context == "":
            print("\n✅ PASSED: Correctly returns empty context")
            passed_tests += 1
        else:
            print("\n❌ FAILED: Should return empty string")
            failed_tests += 1
        
        await rag.clear_session()
        
    except Exception as e:
        print(f"\n❌ FAILED with error: {e}")
        failed_tests += 1
    
    # Summary
    print("\n\n" + "="*70)
    print(" TEST SUMMARY")
    print("="*70)
    print(f"Total Tests:  {total_tests}")
    print(f"✅ Passed:     {passed_tests}")
    print(f"❌ Failed:     {failed_tests}")
    print(f"Success Rate: {(passed_tests/total_tests*100):.1f}%")
    print("="*70 + "\n")
    
    return passed_tests, failed_tests


if __name__ == "__main__":
    print("\n🚀 Starting RAG Context Memory Tests...")
    print("=" * 70)
    
    try:
        passed, failed = asyncio.run(run_simple_tests())
        
        if failed == 0:
            print("🎉 All tests passed! Your RAG system is working correctly.")
            sys.exit(0)
        else:
            print(f"⚠️  {failed} test(s) failed. Please review the output above.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)