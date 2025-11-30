from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from typing import List
from app.services.file_service import FileService
from app.database.supabase_db import get_supabase
import os
import tempfile
from datetime import datetime
import uuid
import json

router = APIRouter(prefix="/upload", tags=["upload"])

@router.post("/")
async def upload_file(
    room_id: str = Form(...),
    file: UploadFile = File(...)
):
    """파일 업로드 - Supabase Storage + DB 저장 + 회로 분석"""
    temp_file_path = None  # 🆕 임시 파일 경로
    
    try:
        supabase = get_supabase()
        
        # 1. 파일 읽기
        file_content = await file.read()
        file_size = len(file_content)
        
        # 2. 고유 파일명 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        filename = file.filename
        if filename.endswith('.kicad_sch'):
            file_extension = '.kicad_sch'
        elif filename.endswith('.kicad_pcb'):
            file_extension = '.kicad_pcb'
        else:
            file_extension = os.path.splitext(filename)[1]
        storage_filename = f"{timestamp}_{unique_id}{file_extension}"
        storage_path = f"{room_id}/{storage_filename}"
        
        # 3. Supabase Storage에 업로드
        try:
            supabase.storage.from_("circuit-files").upload(
                path=storage_path,
                file=file_content,
                file_options={"content-type": file.content_type or "application/octet-stream"}
            )
        except Exception as e:
            print(f"Storage 업로드 에러: {e}")
            raise HTTPException(status_code=500, detail=f"Storage 업로드 실패: {str(e)}")
        
        # 4. Public URL 생성
        public_url = supabase.storage.from_("circuit-files").get_public_url(storage_path)
        
        # 5. 텍스트 파일이면 내용도 추출
        file_text_content = None
        if file.content_type and file.content_type.startswith('text/'):
            try:
                file_text_content = file_content.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    file_text_content = file_content.decode('cp949')
                except:
                    file_text_content = None
        
        # 🆕 6. 회로 파일이면 자동 분석 실행 (ERC 포함)
        analysis_result = None
        if file_extension.lower() in ['.sch', '.brd', '.kicad_sch', '.kicad_pcb']:
            try:
                from app.services.circuit_analyzer import analyze_circuit_file
                
                # 파일 내용을 텍스트로 변환
                if file_text_content is None:
                    try:
                        file_text_content = file_content.decode('utf-8')
                    except:
                        try:
                            file_text_content = file_content.decode('latin-1')
                        except:
                            file_text_content = None
                
                if file_text_content:
                    # 🆕 KiCad 파일이면 ERC용 임시 파일 생성
                    if file_extension.lower() in ['.kicad_sch', '.kicad_pcb']:
                        try:
                            # 임시 디렉토리에 파일 저장
                            temp_dir = tempfile.gettempdir()
                            temp_file_path = os.path.join(temp_dir, f"temp_{unique_id}{file_extension}")
                            
                            with open(temp_file_path, 'wb') as f:
                                f.write(file_content)
                            
                            print(f"✅ 임시 파일 생성: {temp_file_path}")
                        except Exception as temp_error:
                            print(f"⚠️ 임시 파일 생성 실패: {temp_error}")
                            temp_file_path = None
                    
                    # 🆕 분석 실행 (file_path 전달)
                    analysis_result = analyze_circuit_file(
                        file_text_content, 
                        file_extension, 
                        file.filename,
                        file_path=temp_file_path  # 🆕 ERC용 파일 경로
                    )
                    
                    print(f"✅ 회로 분석 완료: {file.filename}")
                    print(f"   상태: {analysis_result.get('summary', {}).get('status', 'unknown')}")
                    print(f"   치명적: {analysis_result.get('summary', {}).get('critical_count', 0)}개")
                    print(f"   오류: {analysis_result.get('summary', {}).get('error_count', 0)}개")
                    print(f"   경고: {analysis_result.get('summary', {}).get('warning_count', 0)}개")
                    
                    # 🆕 ERC 검증 여부 출력
                    validation_info = analysis_result.get('validation', {}).get('validation_info', {})
                    print(f"   논리적 검증: {validation_info.get('logical_validation', 'N/A')}")
                    print(f"   구조적 검증: {validation_info.get('structural_validation', 'N/A')}")
                    
            except Exception as analysis_error:
                print(f"⚠️ 회로 분석 실패 (무시): {analysis_error}")
                import traceback
                traceback.print_exc()
            finally:
                # 🆕 임시 파일 삭제
                if temp_file_path and os.path.exists(temp_file_path):
                    try:
                        os.remove(temp_file_path)
                        print(f"✅ 임시 파일 삭제: {temp_file_path}")
                    except Exception as delete_error:
                        print(f"⚠️ 임시 파일 삭제 실패: {delete_error}")
        
        # 7. DB에 메타데이터 저장
        file_data = {
            "room_id": room_id,
            "file_name": file.filename,
            "file_path": storage_path,
            "file_size": file_size,
            "file_type": file.content_type or "application/octet-stream",
            "storage_url": public_url
        }
        
        # 텍스트 내용이 있으면 추가
        if file_text_content is not None:
            file_data["file_content"] = file_text_content
        
        # 🆕 분석 결과가 있으면 JSON으로 저장
        if analysis_result and analysis_result.get("success"):
            file_data["analysis_result"] = json.dumps(analysis_result, ensure_ascii=False)
            file_data["has_errors"] = analysis_result.get("summary", {}).get("error_count", 0) > 0
            file_data["critical_count"] = analysis_result.get("summary", {}).get("critical_count", 0)  # 🆕
            file_data["error_count"] = analysis_result.get("summary", {}).get("error_count", 0)
            file_data["warning_count"] = analysis_result.get("summary", {}).get("warning_count", 0)
        
        db_response = supabase.table("uploaded_files").insert(file_data).execute()
        
        # 8. 응답 생성
        response_data = {
            "id": db_response.data[0]["id"],
            "filename": file.filename,
            "file_size": file_size,
            "url": public_url
        }
        
        # 🆕 분석 결과 요약 추가
        if analysis_result and analysis_result.get("success"):
            response_data["analysis"] = {
                "success": True,
                "status": analysis_result.get("summary", {}).get("status"),
                "total_issues": analysis_result.get("summary", {}).get("total_issues", 0),  # 🆕
                "critical_count": analysis_result.get("summary", {}).get("critical_count", 0),  # 🆕
                "error_count": analysis_result.get("summary", {}).get("error_count", 0),
                "warning_count": analysis_result.get("summary", {}).get("warning_count", 0),
                "total_components": analysis_result.get("summary", {}).get("total_components", 0),
                "validation_method": analysis_result.get("validation", {}).get("validation_info", {}).get("logical_validation", "Heuristic")  # 🆕
            }
        
        return {
            "success": True,
            "message": "파일 업로드 및 분석 완료" if analysis_result else "파일 업로드 성공",
            "data": response_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"업로드 실패: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"업로드 실패: {str(e)}")
    finally:
        # 🆕 최종 cleanup: 임시 파일이 남아있으면 삭제
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass

@router.get("/room/{room_id}")
async def get_room_files(room_id: str):
    """채팅방의 파일 목록"""
    supabase = get_supabase()
    response = supabase.table("uploaded_files")\
        .select("*")\
        .eq("room_id", room_id)\
        .order("uploaded_at", desc=True)\
        .execute()
    return {"success": True, "data": response.data}

@router.delete("/{file_id}")
async def delete_file(file_id: str):
    """파일 삭제 - Storage + DB"""
    supabase = get_supabase()
    
    # DB에서 파일 정보 조회
    file_info = supabase.table("uploaded_files").select("*").eq("id", file_id).execute()
    if not file_info.data:
        raise HTTPException(status_code=404, detail="파일 없음")
    
    file_path = file_info.data[0]["file_path"]
    
    # Storage에서 파일 삭제
    try:
        supabase.storage.from_("circuit-files").remove([file_path])
    except Exception as e:
        print(f"Storage 삭제 에러: {e}")
    
    # DB에서 삭제
    supabase.table("uploaded_files").delete().eq("id", file_id).execute()
    
    return {"success": True, "message": "삭제 완료"}

@router.get("/download/{file_id}")
async def download_file(file_id: str):
    """파일 다운로드 URL 반환"""
    supabase = get_supabase()
    
    file_info = supabase.table("uploaded_files").select("*").eq("id", file_id).execute()
    if not file_info.data:
        raise HTTPException(status_code=404, detail="파일 없음")
    
    return {
        "success": True,
        "url": file_info.data[0]["storage_url"]
    }