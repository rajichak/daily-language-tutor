# Daily Language Tutor architecture

The tutor uses three rules to decide what a learner should practise next. It checks translations, remembers unresolved mistakes and moves those items to the front of the next quiz. No model inference is required.

```mermaid
flowchart TD
  Lessons[Exported lessons.json] --> Web[Review site]
  Web --> Quiz[Browser assessment]
  Quiz --> Memory[Browser localStorage]
  Memory --> Plan[Practice planner]
  Plan --> Web
  Web -->|Meko and Audit tabs| Worker[Read-only worker]
  Worker -->|Configured artifacts| Demo[Meko demo datapack]
  Local[Streamlit tutor] --> Agents[Python practice agents]
  Agents --> Service[meko_service.py]
  Service <--> Private[Private learner datapack]
```

## Follow one answer

1. In public-review-site/dist/app.js the direction selects the source and target columns. The planner shuffles the selected topic and practice type, puts active mistakes first and takes up to ten rows. Each question offers the target translation and three alternatives.
2. Check answers compares each selected value with the target string. The learning agent adds missed items to a set and removes correctly answered items. Each key contains the first three fields of a lesson row. Editing a translation can therefore change its identity.
3. The browser stores this set by direction, topic and practice type. The last score has its own key. A different browser starts fresh. Clearing site data removes progress. If storage is blocked, scoring still works but recall can fail silently.
4. Try another practice reads the updated set. With several misses, the order within that group can change. Correcting an item removes its priority, though it can still appear in ordinary practice.

## What Meko sees

The public quiz runs in the browser. The Meko and Audit tabs read prepared demo artifacts through meko-public-api/worker/index.js. The worker accepts GET requests for /api/traces and /api/report and selects the corresponding configured hash. The API key, conversation and datapack settings stay on the server. The origin check limits browser access. Anyone able to request the public endpoints may read their output, so only publish synthetic examples. These traces do not describe the visitor’s own quiz.

The local Streamlit entry point is multilingual_tutor.py. Its Python agents use the learner nickname, direction, lesson and practice type to recall mistakes through Meko. A nickname cannot authenticate a learner. Use a private datapack and keep environment files and .tutor-data out of source control. If saving fails, retry in the same session before closing it.

## Reproduce the flow

Serve the review build from the repository root with `python -m http.server 8000 --bind 127.0.0.1 --directory public-review-site/dist`. Open http://127.0.0.1:8000 and deliberately miss one question. Submit and retry in the same mode. The missed question should appear first. Switch topics to check isolation. Use the hosted site for live artifact checks because the worker restricts browser origins.

For the private app follow the README setup and run `python -m unittest discover -s tests -v` with the virtual environment active. Test with a disposable nickname and verify recall after restarting Streamlit.
