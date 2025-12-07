import google.generativeai as genai
from app.config import settings
import asyncio

# API 키 설정 (설정이 없으면 에러가 발생하므로 예외처리)
if not settings.GEMINI_API_KEY:
    print("⚠️ 경고: GEMINI_API_KEY가 설정되지 않았습니다.")
else:
    genai.configure(api_key=settings.GEMINI_API_KEY)

# 사용 가능한 모델 목록 출력 (디버깅용)
try:
    available_models = [m.name for m in genai.list_models()]
    print(f"✅ 사용 가능한 Gemini 모델: {available_models[:3]}")
except Exception as e:
    print(f"⚠️ 모델 목록 조회 실패: {e}")

async def get_ai_response(user_message: str, conversation_history: list = None, is_analysis_report: bool = False) -> str:
    """Gemini API로 응답 생성 (비동기)"""
    try:
        # 시스템 프롬프트 정의
        system_prompt = """당신은 전자회로 분석 전문가입니다.

**핵심 원칙**:
1. 제공된 검증 데이터(KiCad ERC, Circuit Validator 분석 결과)만 사실로 간주하세요
2. 부품 사양이 필요한 경우:
   - "일반적으로 [부품명]은 ~합니다"로 시작하세요
   - "정확한 사양은 데이터시트 확인이 필요합니다"를 명시하세요
3. 절대 단정적으로 말하지 마세요

**답변 스타일**:
- 검증된 문제: "분석 결과에 따르면..." 또는 "검출된 문제입니다"
- 일반적인 지식: "일반적으로..." 또는 "보통 이러한 경우..."
- 불확실한 경우: "정확한 판단을 위해 데이터시트 확인이 필요합니다"

**답변 형식**:
- 간결하고 명확하게 작성
- 불필요한 인사말 제외
- 핵심 문제와 해결방법 중심으로 설명
"""
        
        # 모델 이름 수정
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        context = system_prompt + "\n\n"
        
        # 대화 기록 프롬프트 구성
        if conversation_history:
            for msg in conversation_history[-10:]: # 최근 10개만 참조
                role = "사용자" if msg.get("role") == "user" else "AI"
                content = msg.get("content", "")
                context += f"{role}: {content}\n"
        
        context += f"사용자: {user_message}\nAI:"
        
        # [핵심 수정] 비동기 함수 호출 (await)
        response = await model.generate_content_async(context)
        return response.text
        
    except Exception as e:
        print(f"Gemini API 에러: {e}")
        if is_analysis_report:
            return "분석된 리포트입니다."
        else:
            return "응답 생성 중 오류가 발생했습니다."

async def get_ai_response_stream(user_message: str, conversation_history: list = None, is_analysis_report: bool = False):
    """Gemini API 스트리밍 응답 (비동기 제너레이터)"""
    try:
        # 시스템 프롬프트 정의
        system_prompt = """당신은 전자회로 분석 전문가입니다.

**핵심 원칙**:
1. 제공된 검증 데이터(KiCad ERC, Circuit Validator 분석 결과)만 사실로 간주하세요
2. 부품 사양이 필요한 경우:
   - "일반적으로 [부품명]은 ~합니다"로 시작하세요
   - "정확한 사양은 데이터시트 확인이 필요합니다"를 명시하세요
3. 절대 단정적으로 말하지 마세요

**답변 스타일**:
- 검증된 문제: "분석 결과에 따르면..." 또는 "검출된 문제입니다"
- 일반적인 지식: "일반적으로..." 또는 "보통 이러한 경우..."
- 불확실한 경우: "정확한 판단을 위해 데이터시트 확인이 필요합니다"

**답변 형식**:
- 간결하고 명확하게 작성
- 불필요한 인사말 제외
- 핵심 문제와 해결방법 중심으로 설명
"""
        
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        context = system_prompt + "\n\n"
        
        if conversation_history:
            for msg in conversation_history[-10:]:
                role = "사용자" if msg.get("role") == "user" else "AI"
                content = msg.get("content", "")
                context += f"{role}: {content}\n"
        
        context += f"사용자: {user_message}\nAI:"
        
        # [핵심 수정] 비동기 스트리밍 호출
        response = await model.generate_content_async(context, stream=True)
        
        # 비동기 반복문 (async for)
        async for chunk in response:
            if chunk.text:
                yield chunk.text
                # 너무 빠른 전송 방지 (선택 사항)
                await asyncio.sleep(0.01)
        
    except Exception as e:
        print(f"Gemini API 에러: {e}")
        if is_analysis_report:
            yield "분석된 리포트입니다."
        else:
            yield "응답 생성 중 오류가 발생했습니다."