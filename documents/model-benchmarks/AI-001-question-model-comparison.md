# AI-001 질문 추천 모델 비교

측정일: 2026-07-05  
측정 환경: `damso-ai` Docker container, `/workspace`  
입력: `skills/question/mock_input.json`  
temperature: `1.2`  
기능: 아들이 어머니에게 보낼 질문 추천, `light/medium/deep` 각 3개

## 비교 대상

### OpenRouter 모델

| 모델 | 가격 메모 | context | 1차 latency | 2차 latency | 결과 |
|---|---:|---:|---:|---:|---|
| `microsoft/phi-4` | 유료 저가 | 16,384 | 6.33s | 5.59s | 한국어 문장 품질 불안정 |
| `meta-llama/llama-3.1-8b-instruct` | 유료 저가 | 131,072 | 1.65s | 4.85s | 1차 출력 깨짐, 2차 fallback |
| `sao10k/l3-lunaris-8b` | 유료 저가 | 8,192 | 4.06s | 5.13s | 다국어/깨진 문자열 다수 |
| `cohere/command-r7b-12-2024` | 유료 저가 | 128,000 | 3.97s | 5.72s | 일부 자연스럽지만 부정확/어색한 질문 포함 |
| `nvidia/nemotron-3-ultra-550b-a55b:free` | 무료 | 1,000,000 | 22.35s | 90s 내외 변동 | 품질은 가장 안정적, latency 변동 큼 |
| `nvidia/nemotron-3-super-120b-a12b:free` | 무료 | 1,000,000 | 8.26s | 11~13s 원응답 확인 | JSON 준수 실패, 사고 과정 출력 |

### Local Hugging Face 모델

측정 조건: RTX 4090, `torch.bfloat16`, `device_map=auto`, `max_new_tokens=384`, `temperature=0.7`, `top_p=0.9`

| 모델 | 로드 시간 | warm gen 1 | warm gen 2 | 파싱 | 결과 |
|---|---:|---:|---:|---|---|
| `LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct` | 2.31s | 3.20s | 2.70s | 성공 | 가장 빠름, 품질은 충분하나 약간 단순 |
| `LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct` | 4.63s | 4.95s | 4.77s | 성공 | 품질 더 안정적, latency도 실사용 가능 |

## 품질 메모

- `microsoft/phi-4`: 질문 의도는 맞지만 한국어가 자주 어색하다. 예: "가족들하고 한 대화록논해볼 수 있을까요?"
- `meta-llama/llama-3.1-8b-instruct`: latency는 빠르지만 출력 문자열이 깨지는 경우가 있었다.
- `sao10k/l3-lunaris-8b`: 질문에 영어, 러시아어, 코드 조각 같은 문자열이 섞여 실사용 부적합.
- `cohere/command-r7b-12-2024`: 네 모델 중 후보로는 가장 낫지만, 일부 질문이 맥락을 벗어나거나 어색하다.
- `nvidia/nemotron-3-ultra-550b-a55b:free`: 현재 기본 모델. 실제 OpenRouter 호출에서 `usedFallback=false`로 성공했고 질문 품질이 가장 안정적이었다.
- `nvidia/nemotron-3-super-120b-a12b:free`: JSON mode와 일반 호출 모두에서 JSON만 반환하지 않고 영어 사고 과정을 길게 출력했다. 파싱 실패 후 fallback 처리되므로 현 프롬프트 구조에는 부적합하다.
- `EXAONE-3.5-2.4B-Instruct`: 로컬 모델 기준 가장 빠르다. JSON fenced block으로 반환했고 파싱 성공했다. 일부 질문은 짧고 단순하지만 MVP 질문 추천에는 충분히 후보가 된다.
- `EXAONE-3.5-7.8B-Instruct`: 로컬 모델 기준 2.4B보다 약 2초 느리지만 질문 품질이 더 자연스럽다. 로컬 서빙을 한다면 우선 후보로 볼 수 있다.

## 결론

현 상태에서는 OpenRouter 모델보다 로컬 EXAONE 모델이 latency와 안정성 면에서 더 유리하다.

추천:

1. 1순위: local LLM `EXAONE-3.5-7.8B-Instruct`.
2. 2순위 fallback: cloud LLM `nvidia/nemotron-3-ultra-550b-a55b:free`.
3. latency가 가장 중요하면 local LLM을 `EXAONE-3.5-2.4B-Instruct`로 바꾼다.
4. `cohere/command-r7b-12-2024`는 OpenRouter 저지연 후보로 두되, prompt 강화 또는 temperature 하향 테스트 후 사용한다.
5. `meta-llama/llama-3.1-8b-instruct`, `sao10k/l3-lunaris-8b`, `nvidia/nemotron-3-super-120b-a12b:free`는 질문 추천 기본 모델로 사용하지 않는다.

## 다음 테스트 후보

- `cohere/command-r7b-12-2024` with temperature `0.7~0.9`
- `microsoft/phi-4` with 더 강한 한국어 품질 검증
- `google/gemini-2.5-flash-lite`
- `deepseek/deepseek-v4-flash`
