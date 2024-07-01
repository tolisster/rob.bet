from datetime import datetime

def add_message_to_file(role, content, file, messages=None):
    time_str = datetime.now().strftime('%Y%m%d-%H%M%S-%f')[:-3]
    file.write(f"{time_str} {role}: {content}\n")
    if messages is not None:
        messages.append({ "role": role, "content": content })

class MessageAppender:
    def __init__(self, role, prev_content=None) -> None:
        self.role = role
        self.prev_content = prev_content

    def add_message(self, content, file, messages):
        result = self.prev_content != content
        if result:
            add_message_to_file(self.role, content, file, messages)
            self.prev_content = content
        else:
            messages.append({ "role": self.role, "content": content })

        return result