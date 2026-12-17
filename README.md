# Tamil & Telugu Tutor

[Public demo](https://daily-language-tutor-raji.diceddecor16.chatgpt.site) · [Architecture and review guide](ARCHITECTURE.md)

## Multilingual tutor

### Adaptive practice

The local tutor coordinates three rule-based agents without a paid model API.
The assessment agent checks answers, the learning agent records active mistakes
in Meko, and the planner prioritises those mistakes in the next practice round.
Open **Practice**, submit answers, then choose **Start next practice**. Use the
same learner nickname, direction, lesson and practice type to recall history.
Meko failures are displayed and saving can be retried within the session.
Nicknames are identifiers, not authentication. Use a private datapack for
learner records.

The public review site provides adaptive practice using browser-local storage.
Its progress is separate from the local app's Meko history.

Run the agent tests with

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Choose English → Tamil, English → Telugu, Telugu → Tamil, or Tamil → Telugu. The tutor includes everyday topics such as shopping, home, food, travel, transport, work, phone calls, health, weather, requests and appointments. Conversation lessons cover making plans, running late, returns, payments, clarification, invitations, disagreements and repairs. Each conversation lesson includes eight expressions and five full sentences. Quizzes can practise either phrases or full sentences. Search English, Tamil and Telugu terms across the lesson set.

Run the tutor from this folder in PowerShell.

```powershell
.venv\Scripts\python.exe -m streamlit run multilingual_tutor.py
```

If you have not created `.venv` yet, follow the installation steps below first. The tutor uses the same `.env` and Meko datapack for lesson search and saving or retrieving scores. The previous `telugu_through_tamil.py` command also opens the multilingual tutor.

To switch from the original app, press **Ctrl+C** in its terminal before running the command above.

## Original tutor

This Streamlit app teaches beginner vocabulary and checks quiz answers locally. It can search your Meko knowledge base, save quiz scores to Meko, and look up previous progress. It does not call Claude or require an Anthropic key.

## Run on Windows

Open this folder in VS Code and open **Terminal → New Terminal**. Run the following in PowerShell from the folder containing `language_tutor.py`.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run language_tutor.py
```

The browser opens the tutor. Choose a learning direction and lesson. In the **Meko** section, download `daily_usage_lessons.md` and upload it to your Meko datapack to make the expanded lessons searchable there. Use **Save score to Meko** to store quiz results and **Find previous progress** to retrieve them.

## Meko configuration

The local `.env` file contains the Meko connection settings. If it is missing, copy `.env.example` to `.env` and fill in the values.

```dotenv
MEKO_MCP_URL=https://mcp.mekodata.ai/mcp
MEKO_API_KEY=your_full_meko_api_key
MEKO_DATAPACK_ID=your_datapack_uuid
```

Use the ID of the datapack containing your uploaded lessons. Keep `.env` private. Meko requests require an internet connection and are subject to your Meko plan limits. Lesson browsing and quizzes work without a connection.
