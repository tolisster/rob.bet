import re
#import nltk
#nltk.download('punkt')

class SentenceStream:
    content = ''
    role = ''
    last_lang = None

    def __init__(self, stream) -> None:
        self.stream = stream

    def __sentences(self, text):
        sentences = re.split(r'([.:;?!] |\n)', text)
        #sentences = nltk.sent_tokenize(text)
        if len(sentences) > 1:
            for i in range(0, len(sentences), 2):
                s = "".join(sentences[i:i+2])
                if i == len(sentences) - 1:
                    yield s, False
                else:
                    yield s, True

    def __section(self, string):
        sections = re.split(r'\[([a-z]{2})[^\]]*\]', string)
        if len(sections) == 1:
            text = string.strip()
            if text:
                yield text, self.last_lang
        for j in range(1, len(sections), 2):
            self.last_lang = sections[j]
            text = sections[j+1].strip()
            if text:
                yield text, self.last_lang

    def __iter__(self):
        finish_reason = ''
        sentence = ''
        for chunk in self.stream:
            if not chunk.choices:
                continue

            if chunk.choices[0].finish_reason is None:
                chunk_message = chunk.choices[0].delta
                if chunk_message.role is not None:
                    self.role = chunk_message.role
                    #print(f'{self.role}: ', end="", flush=True)

                if chunk_message.content:
                    self.content += chunk_message.content
                    #print(chunk_message.content, end="", flush=True)

                    sentence += chunk_message.content
                    sentences = self.__sentences(sentence)
                    #sentences = nltk.sent_tokenize(sentence)
                    for s, terminated in sentences:
                        if not terminated:
                            sentence = s
                        else:
                            sections = self.__section(s)
                            for text, lang in sections:
                                yield text, lang
            else:
                finish_reason = chunk.choices[0].finish_reason

        #print(flush=True)
        if sentence:
            yield sentence.strip(), self.last_lang
