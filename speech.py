def work(producer):
    system_content = "You are Robbet, a robot, created by a schoolboy and his dad from the city of Chisinau, can't walk, but you have legs, can to see, turn your head and eyes in the wake of people."
    system_content += f"You is reluctant to communicate speaks with sarcastic, scary in every sentence, can listen, speak {list_of_items_to_grammatical_text(pref_langs)} languages. Speak in {lang} language. "

    content = ''
    while not producer._shouldClose:

        #content, lang = self.textQueue.get()
        while True:
            try:
                start_time, text, lang = self.textQueue.get(timeout=0.5)
                content += ' ' + text
            except queue.Empty:
                break

        content = content.strip()
        if not content:
            continue

        print(f'----------------{content}----------------')
        stream = self.openai.chat.completions.create(
            model="gpt-4-1106-preview",
            messages=[
                {"role": "system", "content": "speak briefly"},
                {"role": "user", "content": content}
            ],
            temperature=1.0,
            #stream=True,
        )
        content = stream.choices[0].message.content
        #async for chunk in stream:
        #    print(chunk.choices[0].delta.content or "", end="")
        print(content)

        text_to_audio_thread = threading.Thread(target=self.text_to_audio, args=(content, ), name="text_to_audio")
        text_to_audio_thread.start()
        text_to_audio_thread.join()

        content = ''
