```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest tests -q
python -m scripts.make_video "topic"
python -m uvicorn app.api.main:create_app --factory --port 8001
python -m streamlit run dashboard/streamlit_app.py
powershell -ExecutionPolicy Bypass -File .\scripts\run_all.ps1
python -m scripts.connect_youtube --list
python -m scripts.connect_youtube 1
python -m scripts.readme_tool status
```












cd frontend
npm run dev




















<!-- 

https://github.com/yaseerairfan/urdu-video-studio?utm_source=chatgpt.com



https://github.com/aryanvarsani/youtube-shayri-studio?utm_source=chatgpt.com



https://github.com/jaydemks/phrasync?utm_source=chatgpt.com -->