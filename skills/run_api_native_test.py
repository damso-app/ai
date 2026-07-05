from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run AI-002~AI-009 through real HTTP API calls.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--media-path", default="data/mock_data.mov")
    parser.add_argument("--stt-input-mode", default="path", choices=["path", "upload"])
    parser.add_argument("--send-user", default="최대현")
    parser.add_argument("--send-role", default="둘째 아들")
    parser.add_argument("--question", default="자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?")
    parser.add_argument("--receive-user", default="최기섭")
    parser.add_argument("--receive-role", default="아버지")
    parser.add_argument("--family-label", default="담소 가족")
    parser.add_argument("--stt-provider", default="auto", choices=["auto", "openrouter", "faster-whisper", "local"])
    parser.add_argument("--openrouter-model", default="microsoft/mai-transcribe-1.5")
    parser.add_argument("--faster-whisper-model", default=None)
    parser.add_argument("--json-output", default="tmp/AI-002-to-AI-010-api-native-test.json")
    parser.add_argument("--markdown-output", default="tmp/AI-002-to-AI-010-api-native-test.md")
    parser.add_argument("--split-output-dir", default=None, help="Optional directory for per-feature JSON files.")
    parser.add_argument(
        "--include-fallback",
        action="store_true",
        help="Also call AI-010 fallback endpoint and include it in outputs.",
    )
    args = parser.parse_args()

    base_url = f"http://{args.host}:{args.port}"
    server = _start_server(args.host, args.port)
    try:
        _wait_for_health(base_url)
        results = _run_pipeline(base_url, args)
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)

    _write_outputs(results, args)
    print(
        json.dumps(
            {
                "markdown": args.markdown_output,
                "json": args.json_output,
                "checks": _build_checks(results),
                "transcript": results["AI-002"].get("transcript", ""),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _start_server(host: str, port: int) -> subprocess.Popen:
    log_path = Path("tmp/api-native-uvicorn.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = log_path.open("w", encoding="utf-8")
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "api.main:app",
            "--host",
            host,
            "--port",
            str(port),
        ],
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )


def _wait_for_health(base_url: str) -> None:
    last_error: Exception | None = None
    for _ in range(30):
        try:
            _get(base_url, "/health", timeout=2)
            return
        except Exception as exc:
            last_error = exc
            time.sleep(0.5)
    raise RuntimeError(f"API server did not become healthy: {last_error}")


def _run_pipeline(base_url: str, args: argparse.Namespace) -> dict[str, Any]:
    results: dict[str, Any] = {}
    context_payload = {
        "send_user": args.send_user,
        "send_role": args.send_role,
        "question": args.question,
        "receive_user": args.receive_user,
        "receive_role": args.receive_role,
    }
    stt_payload = {
        "answerId": "ans_001",
        "questionId": "q_001",
        **context_payload,
        "language": "ko",
        "speakerHint": f"{args.receive_user}({args.receive_role})",
        "providerMode": args.stt_provider,
        "openrouterModel": args.openrouter_model,
    }
    if args.faster_whisper_model:
        stt_payload["modelName"] = args.faster_whisper_model
    if args.stt_input_mode == "upload":
        results["AI-002"] = _post_multipart(
            base_url,
            "/ai/stt/transcribe-file",
            fields=stt_payload,
            file_field="file",
            file_path=Path(args.media_path),
            timeout=120,
        )
    else:
        results["AI-002"] = _post(
            base_url,
            "/ai/stt/transcribe",
            {**stt_payload, "mediaPath": args.media_path},
            timeout=120,
        )

    transcript = results["AI-002"].get("transcript", "")
    results["AI-003"] = _post(
        base_url,
        "/ai/summary/generate",
        {
            **context_payload,
            "transcript": transcript,
            "recordedAt": "2026-07-05T19:45:00+09:00",
        },
    )
    results["AI-004"] = _post(
        base_url,
        "/ai/quotes/extract",
        {
            **context_payload,
            "transcript": transcript,
        },
    )
    results["AI-005"] = _post(
        base_url,
        "/ai/keywords/emotion-tags",
        {
            **context_payload,
            "transcript": transcript,
        },
    )
    results["AI-006"] = _post(
        base_url,
        "/ai/questions/follow-up",
        {
            **context_payload,
            "transcript": transcript,
            "sensitivityFlags": [],
        },
    )
    results["AI-007"] = _post(
        base_url,
        "/ai/safety/review",
        {
            **context_payload,
            "transcript": transcript,
            "shareTarget": "family",
        },
    )
    results["AI-008"] = _post(
        base_url,
        "/ai/status/calculate",
        {
            **context_payload,
            "jobId": "job_ai_native_001",
            "completedSteps": ["upload", "stt", "summary", "quotes", "emotion_tags", "diary"],
            "reviewRequired": results["AI-007"].get("reviewRequired", False),
        },
    )
    job_query = urllib.parse.urlencode({"status": "completed", **context_payload})
    results["AI-008-GET"] = _get(base_url, f"/ai/jobs/job_ai_native_001?{job_query}")
    results["AI-009"] = _post(
        base_url,
        "/ai/fourcut/metadata",
        {
            **context_payload,
            "familyLabel": args.family_label,
            "entries": [
                {
                    "question": args.question,
                    "quote": results["AI-004"].get("representativeQuote", ""),
                    "durationMs": 20000,
                }
            ],
            "safety": {"reviewRequired": results["AI-007"].get("reviewRequired", False)},
        },
    )
    if args.include_fallback:
        results["AI-010"] = _post(
            base_url,
            "/ai/fallback/result",
            {
                **context_payload,
                "jobId": "job_ai_native_001",
                "failedStep": "llm_processing",
                "hasTranscript": bool(transcript),
            },
        )
    return results


def _post(base_url: str, path: str, payload: dict[str, Any], timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(
        base_url + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _post_multipart(
    base_url: str,
    path: str,
    *,
    fields: dict[str, Any],
    file_field: str,
    file_path: Path,
    timeout: int = 30,
) -> dict[str, Any]:
    boundary = f"----DamsoBoundary{int(time.time() * 1000)}"
    body_parts: list[bytes] = []
    for key, value in fields.items():
        body_parts.append(f"--{boundary}\r\n".encode("utf-8"))
        body_parts.append(
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode("utf-8")
        )

    filename = file_path.name
    body_parts.append(f"--{boundary}\r\n".encode("utf-8"))
    body_parts.append(
        (
            f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8")
    )
    body_parts.append(file_path.read_bytes())
    body_parts.append(b"\r\n")
    body_parts.append(f"--{boundary}--\r\n".encode("utf-8"))

    request = urllib.request.Request(
        base_url + path,
        data=b"".join(body_parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get(base_url: str, path: str, timeout: int = 30) -> dict[str, Any]:
    with urllib.request.urlopen(base_url + path, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _write_outputs(results: dict[str, Any], args: argparse.Namespace) -> None:
    json_path = Path(args.json_output)
    markdown_path = Path(args.markdown_output)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(_build_markdown(results, args), encoding="utf-8")
    if args.split_output_dir:
        _write_split_outputs(results, Path(args.split_output_dir))


def _write_split_outputs(results: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    file_names = {
        "AI-002": "AI-002-stt.json",
        "AI-003": "AI-003-diary-summary.json",
        "AI-004": "AI-004-quote-extraction.json",
        "AI-005": "AI-005-emotion-tags.json",
        "AI-006": "AI-006-follow-up-question.json",
        "AI-007": "AI-007-safety-review.json",
        "AI-008": "AI-008-processing-status.json",
        "AI-008-GET": "AI-008-job-status-get.json",
        "AI-009": "AI-009-fourcut-metadata.json",
    }
    for key, file_name in file_names.items():
        if key not in results:
            continue
        (output_dir / file_name).write_text(
            json.dumps(results[key], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def _build_markdown(results: dict[str, Any], args: argparse.Namespace) -> str:
    kst = timezone(timedelta(hours=9))
    created_at = datetime.now(kst).isoformat(timespec="seconds")
    stt = results["AI-002"]
    stt_meta = stt.get("meta", {})
    lines = [
        "# AI-002~AI-009 API Native Return 결과",
        "",
        f"- 생성시각: {created_at}",
        f"- 입력 영상: `{args.media_path}`",
        f"- 보내는 사람: `{args.send_user}` / `{args.send_role}`",
        f"- 받는 사람: `{args.receive_user}` / `{args.receive_role}`",
        f"- 질문: {args.question}",
        f"- STT input mode: `{args.stt_input_mode}`",
        "- 호출 방식: uvicorn 서버 기동 후 HTTP API 요청",
        f"- STT provider mode: `{args.stt_provider}`",
        f"- STT model: `{stt_meta.get('model')}`",
        f"- STT fallback 사용 여부: `{stt_meta.get('usedFallback')}`",
        f"- 전체 JSON: `{args.json_output}`",
        "",
        "## AI-002 STT",
        "",
        f"- provider: `{stt_meta.get('provider')}`",
        f"- model: `{stt_meta.get('model')}`",
        f"- audioFormat: `{stt_meta.get('audioFormat')}`",
        f"- usage: `{stt_meta.get('usage', {})}`",
        "",
        stt.get("transcript", ""),
        "",
        "## AI-003 Summary",
        "",
        f"- 제목: {results['AI-003'].get('diaryTitle')}",
        f"- 한 줄 요약: {results['AI-003'].get('oneLineSummary')}",
        f"- sourceGrounded: `{results['AI-003'].get('sourceGrounded')}`",
        "",
        "## AI-004 Quote",
        "",
        f"- 대표 명대사: {results['AI-004'].get('representativeQuote')}",
        "",
        "## AI-005 Emotion Tags",
        "",
        f"- tags: `{results['AI-005'].get('emotionTags')}`",
        f"- keywords: `{results['AI-005'].get('keywordCandidates')}`",
        "",
        "## AI-006 Follow-up",
        "",
    ]
    lines.extend(f"- {item}" for item in results["AI-006"].get("followUpQuestions", []))
    lines.extend(
        [
            "",
            "## AI-007 Safety",
            "",
            f"- reviewRequired: `{results['AI-007'].get('reviewRequired')}`",
            f"- flags: `{results['AI-007'].get('sensitivityFlags')}`",
            "",
            "## AI-008 Status",
            "",
            f"- POST status: `{results['AI-008'].get('status')}` / progress `{results['AI-008'].get('progress')}`",
            f"- GET status: `{results['AI-008-GET'].get('status')}` / progress `{results['AI-008-GET'].get('progress')}`",
            "",
            "## AI-009 Four-cut",
            "",
            f"- shareTitle: {results['AI-009'].get('shareTitle')}",
            f"- clips: `{results['AI-009'].get('clips')}`",
        ]
    )
    if "AI-010" in results:
        lines.extend(
            [
                "",
                "## AI-010 Fallback",
                "",
                f"- fallbackUsed: `{results['AI-010'].get('fallbackUsed')}`",
                f"- retryable: `{results['AI-010'].get('retryable')}`",
            ]
        )
    return "\n".join(lines) + "\n"


def _build_checks(results: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "AI-002-provider": results["AI-002"].get("meta", {}).get("provider"),
        "AI-002-usedFallback": results["AI-002"].get("meta", {}).get("usedFallback"),
        "AI-003-sourceGrounded": results["AI-003"].get("sourceGrounded"),
        "AI-007-reviewRequired": results["AI-007"].get("reviewRequired"),
        "AI-008-status": results["AI-008"].get("status"),
        "AI-009-clipCount": len(results["AI-009"].get("clips", [])),
        "interviewContext": results["AI-002"].get("interviewContext"),
    }
    if "AI-010" in results:
        checks["AI-010-fallbackUsed"] = results["AI-010"].get("fallbackUsed")
    return checks


if __name__ == "__main__":
    main()
