import orjsonl
import json

file_path = r"C:\Users\galzi\.claude\projects\C--Users-galzi-src-gal-ziv-professional-content\e6629914-a396-439d-a2f7-df6dc1ccd108.jsonl"

def analyze_log(path):
    try:
        data = orjsonl.load(path)
        print(f"Total entries: {len(data)}")
        
        for i, entry in enumerate(data):
            e_type = entry.get('type')
            e_subtype = entry.get('subtype')
            
            # Print user prompts
            if e_type == 'user' and not entry.get('isMeta'):
                content = entry.get('message', {}).get('content')
                print(f"\n--- Entry {i} (USER) ---")
                print(f"Content: {content}")
            
            # Print assistant responses
            if e_type == 'assistant':
                message = entry.get('message', {})
                role = message.get('role')
                content = message.get('content')
                print(f"\n--- Entry {i} (ASSISTANT) ---")
                if isinstance(content, list):
                    for part in content:
                        p_type = part.get('type')
                        if p_type == 'text':
                            print(f"  [Text]: {part.get('text')[:500]}...")
                        elif p_type == 'tool_use':
                            print(f"  [Tool Use]: {part.get('name')} (ID: {part.get('id')})")
                        elif p_type == 'thinking':
                            print(f"  [Thinking]: {part.get('thinking')[:200]}...")
                else:
                    print(f"  Content: {str(content)[:500]}...")
            
            # Print tool outputs
            if e_type == 'tool_result':
                print(f"\n--- Entry {i} (TOOL RESULT) ---")
                print(f"  Tool Use ID: {entry.get('toolUseID')}")
                print(f"  Status: {entry.get('status')}")
            
            # Print last-prompt (this is often where Claude Code shows what it sent to the API)
            if e_type == 'last-prompt':
                print(f"\n--- Entry {i} (LAST PROMPT) ---")
                # print(f"  Data keys: {entry.keys()}")
                # Usually contains 'messages'
                messages = entry.get('messages', [])
                print(f"  Number of messages in prompt: {len(messages)}")
                if messages:
                    last_msg = messages[-1]
                    print(f"  Last message role: {last_msg.get('role')}")

        # Print all entries after the last one we saw
        print("\n--- Remaining entries ---")
        for i, entry in enumerate(data[40:]):
            idx = 40 + i
            print(f"Entry {idx}: Type={entry.get('type')}, Subtype={entry.get('subtype')}")
            if entry.get('type') == 'system':
                print(f"  Subtype: {entry.get('subtype')}")
                if entry.get('subtype') == 'error':
                    print(f"  Error: {entry.get('error')}")
            if entry.get('type') == 'assistant':
                print(f"  Assistant message: {entry.get('message')}")

    except Exception as e:
        print(f"Error reading log: {e}")

if __name__ == "__main__":
    analyze_log(file_path)
