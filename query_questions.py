import json
import requests
import sys

API_URL = "http://localhost:8005/query"
PARTICIPANT_ID = "ModelMakers"

def query_api(question_text):
    """Send query to the API and return the parsed answer."""
    payload = {"query": question_text, "top_k": 30, "score_threshold": 0.1}
    try:
        response = requests.post(API_URL, json=payload)
        response.raise_for_status()
        data = response.json()
        # Expecting list of dicts with 'answer' keys
        if isinstance(data, list) and len(data) > 0:
            return data[0].get("answer", "")
        elif isinstance(data, dict) and "answer" in data:
            return data["answer"]
        else:
            return ""
    except Exception as e:
        print(f"Error querying API for '{question_text}': {e}")
        return ""

def main(input_file, output_file):
    with open(input_file, "r") as f:
        questions_data = json.load(f)

    results = {"participant_id": PARTICIPANT_ID, "answers": []}

    for item in questions_data.get("questions", []):
        qid = item.get("id")
        question_text = item.get("question")
        print(f"Processing {qid}: {question_text}")
        answer = query_api(question_text)
        print(f"  Answer: {answer}\n")
        results["answers"].append({"question_id": qid, "answer": answer})

    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\nSaved results to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python query_questions.py <input_file.json> <output_file.json>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]
    main(input_file, output_file)
