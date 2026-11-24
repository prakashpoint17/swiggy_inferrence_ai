from pprint import pprint

from app.agents.graph import agent


initial_state = {
    "question": "Which five restaurants have the highest orders?",
    "schema": {},
    "sql": "",
    "results": {},
    "answer": "",
    "error": "",
    "retry_count": 0,
    "chat_history": []
}


print("\n========== SWIGGY INSIGHT AI ==========\n")

config = {
    "configurable": {
        "thread_id": "swiggy_user_001"
    }
}

result = agent.invoke(initial_state, config=config)


if result.get("error"):

    print("\n========== AGENT ERROR ==========\n")
    print(result["error"])
    print("Retries used:", result["retry_count"])

else:

    print("\n========== GENERATED SQL ==========\n")
    print(result["sql"])

    print("\n========== MYSQL RESULTS ==========\n")
    print(result["results"]["rows"])

    print("\n========== AI BUSINESS ANSWER ==========\n")
    print(result["answer"])

    print("\nRetries used:", result["retry_count"])
    
    print("\n========== FOLLOW-UP QUESTION ==========")
    
    print("\n[TEST] Sending follow-up question...")

    followup_state = {
        "question": "Show only the top three."
    }

    followup_result = agent.invoke(
        followup_state,
        config=config
    )
    
    print("[TEST] Follow-up completed.")

    print("\nFOLLOW-UP SQL:")
    print(followup_result["sql"])

    print("\nFOLLOW-UP RESULTS:")
    pprint(followup_result["results"]["rows"])

    print("\nFOLLOW-UP ANSWER:")
    print(followup_result["answer"])