import google.generativeai as genai
from app.config import settings
import asyncio

# API 키 설정 (설정이 없으면 에러가 발생하므로 예외처리)
if not settings.GEMINI_API_KEY:
    print("⚠️ 경고: GEMINI_API_KEY가 설정되지 않았습니다.")
else:
    genai.configure(api_key=settings.GEMINI_API_KEY)

async def get_ai_response(user_message: str, conversation_history: list = None) -> str:
    """Gemini API로 응답 생성 (비동기)"""
    try:
        # 모델 이름 수정 (1.5 Flash 권장)
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        context = ""
        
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
        return "AI 응답 생성 중 오류가 발생했습니다. (API 키를 확인해주세요)"

async def get_ai_response_stream(user_message: str, conversation_history: list = None):
    """Gemini API 스트리밍 응답 (비동기 제너레이터)"""
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        context = ""
        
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
        yield "응답 생성 중 오류가 발생했습니다."