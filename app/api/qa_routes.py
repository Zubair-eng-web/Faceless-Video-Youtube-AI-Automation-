"""QA API: GET /qa (overview), GET /videos/{id}/qa, POST /videos/{id}/qa/review."""
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app.core import db
from app.services import qa_score as qa


class ReviewBody(BaseModel):
    code: str = Field(min_length=1, max_length=60)
    status: str = Field(pattern="^(accepted|needs_fix)$")
    note: str = Field(default="", max_length=500)


def register_qa_routes(app: FastAPI, path) -> None:
    qa.init_reviews(path)

    def video_or_404(video_id):
        v = db.get_video(path, video_id)
        if v is None:
            raise HTTPException(404, "Video not found")
        return v

    @app.get("/qa")
    def qa_overview(limit: int = Query(50, ge=1, le=200)):
        rows = []
        for v in db.list_videos(path, None, None, limit):
            if v["status"] in ("queued", "generating") or not v.get("run_dir"):
                continue
            r = qa.build_qa(v["run_dir"], v.get("quality_json"), reviews=qa.get_reviews(path, v["id"]))
            rows.append({"id": v["id"], "title": v.get("title") or v.get("topic") or "", "status": v["status"],
                         "available": r["available"], "score": r.get("score"), "grade": r.get("grade"),
                         "errors": r.get("errors"), "warnings": r.get("warnings"),
                         "unreviewed_errors": r.get("unreviewed_errors")})
        return {"videos": rows}

    @app.get("/videos/{video_id}/qa")
    def video_qa(video_id: int, deep: bool = False):
        v = video_or_404(video_id)
        return qa.build_qa(v.get("run_dir"), v.get("quality_json"), deep=deep,
                           reviews=qa.get_reviews(path, video_id))

    @app.post("/videos/{video_id}/qa/review")
    def video_qa_review(video_id: int, body: ReviewBody):
        v = video_or_404(video_id)
        report = qa.build_qa(v.get("run_dir"), v.get("quality_json"))
        if not report["available"]:
            raise HTTPException(409, report["reason"])
        if body.code not in {i["code"] for i in report["issues"]}:
            raise HTTPException(422, "This check is not in the video's report")
        return qa.set_review(path, video_id, body.code, body.status, body.note)