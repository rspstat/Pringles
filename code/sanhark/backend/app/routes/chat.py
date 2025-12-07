from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.database.supabase_db import get_supabase
from app.services.gemini_service import get_ai_response_stream
from fastapi.responses import StreamingResponse
import json
import re
import requests

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatRequest(BaseModel):
    room_id: str
    message: str

class CreateRoomRequest(BaseModel):
    name: str
    description: Optional[str] = None

class UpdateRoomRequest(BaseModel):
    name: str

class AnalysisRequest(BaseModel):
    analysis_data: Dict[str, Any]

# 채팅방 생성
@router.post("/rooms")
async def create_room(request: CreateRoomRequest):
    supabase = get_supabase()
    data = {"name": request.name, "description": request.description}
    response = supabase.table("chat_rooms").insert(data).execute()
    return {"success": True, "data": response.data[0]}

# 채팅방 목록
@router.get("/rooms")
async def get_rooms():
    supabase = get_supabase()
    response = supabase.table("chat_rooms").select("*").order("created_at", desc=True).execute()
    return {"success": True, "data": response.data}

# 채팅방 이름 수정
@router.put("/rooms/{room_id}")
async def update_room(room_id: str, request: UpdateRoomRequest):
    supabase = get_supabase()
    response = supabase.table("chat_rooms").update({"name": request.name}).eq("id", room_id).execute()
    if not response.data:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다")
    return {"success": True, "data": response.data[0]}

# 채팅방 삭제
@router.delete("/rooms/{room_id}")
async def delete_room(room_id: str):
    supabase = get_supabase()
    
    try:
        # 1. 해당 채팅방의 파일 목록 조회
        try:
            files_response = supabase.table('uploaded_files')\
                .select('*')\
                .eq('room_id', room_id)\
                .execute()
            
            # 2. Storage에서 파일 삭제
            if files_response.data:
                file_paths = []
                for file in files_response.data:
                    file_path = file.get('file_path')
                    if file_path:
                        file_paths.append(file_path)
                
                if file_paths:
                    try:
                        supabase.storage.from_('circuit-files').remove(file_paths)
                        print(f"✅ Storage에서 {len(file_paths)}개 파일 삭제됨")
                    except Exception as storage_error:
                        print(f"⚠️ Storage 파일 삭제 실패 (무시): {storage_error}")
            
            # 3. DB에서 파일 레코드 삭제
            supabase.table('uploaded_files').delete().eq('room_id', room_id).execute()
            print(f"✅ DB에서 파일 레코드 삭제됨")
        except Exception as file_error:
            print(f"⚠️ 파일 삭제 중 오류 (무시하고 계속): {file_error}")
        
        # 4. 메시지 삭제
        supabase.table('chat_messages').delete().eq('room_id', room_id).execute()
        print(f"✅ 메시지 삭제됨")
        
        # 5. 채팅방 삭제
        response = supabase.table("chat_rooms").delete().eq("id", room_id).execute()
        print(f"✅ 채팅방 삭제됨")
        
        if not response.data:
            raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다")
        
        return {"success": True, "message": "채팅방과 파일이 삭제되었습니다"}
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 채팅방 삭제 오류: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# 메시지 전송 (스트리밍) - 파일 읽기 + 분석 결과 포함
@router.post("/message/stream")
async def send_message_stream(request: ChatRequest):
    supabase = get_supabase()
    
    # 🆕 첨부 파일 ID 추출
    attached_file_ids = []
    if "[첨부된 파일]" in request.message:
        # 메시지에서 URL 추출하여 파일 ID 찾기
        files_response = supabase.table('uploaded_files')\
            .select('id, storage_url')\
            .eq('room_id', request.room_id)\
            .execute()
        
        for file_record in files_response.data:
            if file_record['storage_url'] in request.message:
                attached_file_ids.append(file_record['id'])
    
    # 사용자 메시지 저장
    user_msg = {
        "room_id": request.room_id,
        "role": "user",
        "content": request.message,
        "attached_file_ids": attached_file_ids  # 🆕
    }
    supabase.table("chat_messages").insert(user_msg).execute()
    
    # 대화 내역 가져오기
    history = supabase.table("chat_messages")\
        .select("role, content")\
        .eq("room_id", request.room_id)\
        .order("created_at", desc=False)\
        .execute()
    
    conversation_history = [
        {"role": msg["role"], "content": msg["content"]} 
        for msg in history.data
    ]
    
    # 메시지에서 파일 URL 추출 및 내용 읽기
    message_with_content = request.message
    print(f"원본 메시지: {request.message}")

    # 🆕 분석 결과 가져오기
    analysis_summary = ""
    if "[첨부된 파일]" in request.message:
        # 채팅방의 파일 목록 조회
        files_response = supabase.table('uploaded_files')\
            .select('*')\
            .eq('room_id', request.room_id)\
            .order('uploaded_at', desc=True)\
            .execute()
        
        if files_response.data:
            # 가장 최근 파일의 분석 결과 확인
            for file_record in files_response.data:
                analysis_json = file_record.get('analysis_result')
                if analysis_json:
                    try:
                        analysis_data = json.loads(analysis_json) if isinstance(analysis_json, str) else analysis_json
                        
                        # 디버깅: 분석 데이터 구조 확인
                        print(f"[DEBUG] analysis_data keys: {list(analysis_data.keys()) if isinstance(analysis_data, dict) else 'not a dict'}")
                        if isinstance(analysis_data, dict) and 'validation' in analysis_data:
                            val = analysis_data['validation']
                            print(f"[DEBUG] validation keys: {list(val.keys())}")
                            print(f"[DEBUG] validation.errors count: {len(val.get('errors', []))}")
                            print(f"[DEBUG] validation.warnings count: {len(val.get('warnings', []))}")
                        
                        # 분석 결과를 AI용 텍스트로 포맷팅
                        from app.services.circuit_analyzer import format_analysis_for_ai
                        analysis_text = format_analysis_for_ai(analysis_data)
                        analysis_summary += f"\n\n{analysis_text}\n"
                        print(f"📊 분석 결과 추가됨: {file_record.get('file_name')}")
                        print(f"[DEBUG] Formatted text length: {len(analysis_text)}")
                    except Exception as e:
                        print(f"분석 결과 파싱 오류: {e}")
                        import traceback
                        traceback.print_exc()
        
        # URL 패턴 추출 및 파일 내용 읽기
        urls = re.findall(r'https?://[^\s]+', request.message)
        print(f"추출된 URLs: {urls}")
        
        for url in urls:
            try:
                print(f"파일 다운로드 시도: {url}")
                
                # Supabase Storage URL에서 파일 경로 추출
                if 'circuit-files' in url:
                    path_parts = url.split('/circuit-files/')
                    if len(path_parts) > 1:
                        file_path = path_parts[1].split('?')[0]
                        print(f"파일 경로: {file_path}")
                        
                        # Supabase Storage에서 직접 다운로드
                        file_bytes = supabase.storage.from_("circuit-files").download(file_path)
                        print(f"파일 다운로드 성공: {len(file_bytes)} bytes")
                        
                        # 텍스트 파일 내용 읽기
                        try:
                            file_content = file_bytes.decode('utf-8')
                            print(f"파일 내용 (UTF-8): {file_content[:100]}")
                            message_with_content += f"\n\n[파일 내용]\n{file_content}\n"
                        except UnicodeDecodeError:
                            try:
                                file_content = file_bytes.decode('cp949')
                                print(f"파일 내용 (cp949): {file_content[:100]}")
                                message_with_content += f"\n\n[파일 내용]\n{file_content}\n"
                            except:
                                message_with_content += f"\n\n[파일 읽기 실패: 인코딩 오류]\n"
                else:
                    # 일반 HTTP URL
                    file_response = requests.get(url, timeout=10)
                    if file_response.status_code == 200:
                        try:
                            file_content = file_response.content.decode('utf-8')
                            message_with_content += f"\n\n[파일 내용]\n{file_content}\n"
                        except UnicodeDecodeError:
                            try:
                                file_content = file_response.content.decode('cp949')
                                message_with_content += f"\n\n[파일 내용]\n{file_content}\n"
                            except:
                                message_with_content += f"\n\n[파일 읽기 실패: 인코딩 오류]\n"
            except Exception as e:
                print(f"파일 읽기 실패: {e}")

    # 🆕 분석 결과를 메시지에 추가
    is_analysis_report = bool(analysis_summary)
    
    # 파일만 첨부하고 메시지가 비어있으면 분석 요약을 포함한 메시지 반환
    user_message_only = request.message.replace("[첨부된 파일]", "").strip()
    # URL 패턴도 제거하여 실제 사용자 메시지만 확인
    user_message_only = re.sub(r'https?://[^\s]+', '', user_message_only).strip()
    user_message_only = re.sub(r'-\s*\w+\.\w+:', '', user_message_only).strip()  # "- filename:" 패턴 제거
    
    if is_analysis_report and not user_message_only:
        # 파일만 첨부하고 질문이 없는 경우 - 간단한 안내만 표시하되 분석 요약은 DB에 저장
        print(f"[INFO] 파일만 첨부됨 - 분석 요약은 숨김 처리")
        
        async def stream_fixed_response():
            # 사용자에게는 간단한 안내만 표시
            user_visible_response = "회로 파일이 성공적으로 분석되었습니다.\n\n분석 리포트를 확인하시고, 궁금한 점이 있으시면 언제든지 질문해주세요!"
            yield f"data: {json.dumps({'text': user_visible_response})}\n\n"
            
            # DB에는 분석 요약을 포함하여 저장 (이후 대화에서 AI가 참조 가능)
            # 사용자 메시지는 보이는 내용만, AI 메시지는 분석 요약 포함
            ai_msg = {
                "room_id": request.room_id,
                "role": "assistant",
                "content": f"[내부 참조용 - 분석 요약]\n{analysis_summary}\n\n{user_visible_response}",
                "attached_file_ids": attached_file_ids
            }
            supabase.table("chat_messages").insert(ai_msg).execute()
            yield f"data: {json.dumps({'done': True})}\n\n"
        
        return StreamingResponse(stream_fixed_response(), media_type="text/event-stream")
    
    # 일반 질문이 있는 경우 - AI 호출
    # 분석 요약이 있으면 프롬프트에 추가 (대화 기록에도 이미 포함되어 있음)
    if analysis_summary and user_message_only:
        message_with_content = analysis_summary + "\n\n사용자 질문: " + message_with_content

    print(f"AI에게 전달되는 메시지: {message_with_content[:500]}")

    # 스트리밍 응답 생성
    async def stream_response():
        full_response = ""
        try:
            async for chunk in get_ai_response_stream(message_with_content, conversation_history, is_analysis_report):
                full_response += chunk
                yield f"data: {json.dumps({'text': chunk})}\n\n"
        except Exception as e:
            print(f"❌ Gemini API 오류: {e}")
            # API 키가 없으면 분석 결과만 반환
            if is_analysis_report:
                full_response = "분석된 리포트입니다."
            else:
                full_response = "응답 생성 중 오류가 발생했습니다."
            yield f"data: {json.dumps({'text': full_response})}\n\n"
        
        # 완료 후 DB에 저장
        ai_msg = {
            "room_id": request.room_id,
            "role": "assistant",
            "content": full_response,
            "attached_file_ids": attached_file_ids  # 🆕 AI 메시지에도 연결
        }
        supabase.table("chat_messages").insert(ai_msg).execute()
        yield f"data: {json.dumps({'done': True})}\n\n"
    
    return StreamingResponse(stream_response(), media_type="text/event-stream")

# 메시지 조회
@router.get("/messages/{room_id}")
async def get_messages(room_id: str):
    supabase = get_supabase()
    response = supabase.table("chat_messages")\
        .select("*")\
        .eq("room_id", room_id)\
        .order("created_at", desc=False)\
        .execute()
    return {"success": True, "data": response.data}


# 🆕 채팅방 분석 결과 저장
@router.post("/rooms/{room_id}/analysis")
async def save_room_analysis(room_id: str, request: AnalysisRequest):
    supabase = get_supabase()
    
    try:
        # 기존 분석 결과 확인
        existing = supabase.table("room_analysis")\
            .select("*")\
            .eq("room_id", room_id)\
            .execute()
        
        analysis_data = request.analysis_data
        
        if existing.data:
            # 업데이트
            response = supabase.table("room_analysis")\
                .update({
                    "analysis_data": json.dumps(analysis_data),
                    "updated_at": "now()"
                })\
                .eq("room_id", room_id)\
                .execute()
        else:
            # 새로 생성
            response = supabase.table("room_analysis")\
                .insert({
                    "room_id": room_id,
                    "analysis_data": json.dumps(analysis_data)
                })\
                .execute()
        
        return {"success": True, "data": response.data[0] if response.data else {}}
    except Exception as e:
        print(f"분석 결과 저장 오류: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 🆕 채팅방 분석 결과 조회
@router.get("/rooms/{room_id}/analysis")
async def get_room_analysis(room_id: str):
    supabase = get_supabase()
    
    try:
        response = supabase.table("room_analysis")\
            .select("*")\
            .eq("room_id", room_id)\
            .execute()
        
        if not response.data:
            raise HTTPException(status_code=404, detail="분석 결과 없음")
        
        analysis_record = response.data[0]
        analysis_data = analysis_record.get("analysis_data")
        
        # JSON 문자열이면 파싱
        if isinstance(analysis_data, str):
            analysis_data = json.loads(analysis_data)
        
        return {
            "success": True,
            "data": analysis_data,
            "updated_at": analysis_record.get("updated_at")
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"분석 결과 조회 오류: {e}")
        raise HTTPException(status_code=500, detail=str(e))