from fastapi import APIRouter, HTTPException
from app.database.supabase_db import get_supabase
import requests
import traceback
import json

# prefix를 명확하게 지정하는 것이 좋습니다.
router = APIRouter(prefix="/storage", tags=["storage"])

@router.get("/files")
def get_storage_files():
    """
    DB에서 모든 파일 조회
    (주의: Supabase 동기 클라이언트를 사용하므로 async를 제거했습니다)
    """
    try:
        supabase = get_supabase()
        
        # DB에서 파일 목록 가져오기
        response = supabase.table('uploaded_files')\
            .select('*')\
            .order('uploaded_at', desc=True)\
            .execute()
        
        files = []
        for file in response.data:
            # 분석 결과 JSON 파싱 (문자열로 저장되어 있을 경우)
            analysis_data = file.get('analysis_result')
            if isinstance(analysis_data, str):
                try:
                    analysis_data = json.loads(analysis_data)
                except:
                    pass

            files.append({
                'id': file.get('id'),
                'name': file.get('file_name'),
                'display_name': file.get('file_name'),
                'file_url': file.get('storage_url'),
                'file_content': file.get('file_content'),
                'file_type': file.get('file_type'),
                'file_size': file.get('file_size'),
                'uploaded_at': file.get('uploaded_at'),
                'room_id': file.get('room_id'),
                # [중요] 분석 결과와 요약 정보를 같이 내려줘야 프론트에서 보여줄 수 있음
                'analysis_result': analysis_data,
                'has_errors': file.get('has_errors'),
                'error_count': file.get('error_count'),
                'critical_count': file.get('critical_count')
            })
        
        return {"success": True, "data": files}
    except Exception as e:
        print(f"❌ 파일 조회 오류: {e}")
        traceback.print_exc()
        return {"success": False, "error": str(e), "data": []}

@router.get("/files/{file_id}/content")
def get_file_content(file_id: str):
    """파일 내용 조회 (텍스트)"""
    try:
        supabase = get_supabase()
        
        # DB에서 파일 정보 가져오기
        response = supabase.table('uploaded_files')\
            .select('*')\
            .eq('id', file_id)\
            .single()\
            .execute()
        
        if not response.data:
            return {"success": False, "error": "파일을 찾을 수 없습니다"}
        
        # 1. DB에 텍스트 내용이 이미 있으면 반환 (가장 빠름)
        if response.data.get('file_content'):
            return {"success": True, "content": response.data.get('file_content')}
        
        # 2. 없으면 Storage URL에서 다운로드 (requests 사용)
        file_url = response.data.get('storage_url')
        if file_url:
            # requests는 동기 함수이므로 여기서 바로 호출 (FastAPI가 쓰레드 처리함)
            file_response = requests.get(file_url)
            
            if file_response.status_code == 200:
                content = ""
                try:
                    content = file_response.content.decode('utf-8')
                except:
                    try:
                        content = file_response.content.decode('cp949')
                    except:
                        content = "이 파일은 텍스트로 표시할 수 없습니다 (바이너리 데이터)."
                
                return {"success": True, "content": content}
        
        return {"success": False, "error": "파일 내용을 불러올 수 없습니다"}
    except Exception as e:
        print(f"❌ 파일 내용 조회 오류: {e}")
        return {"success": False, "error": str(e)}

@router.get("/files/{file_id}/analysis")
def get_file_analysis(file_id: str):
    """파일 분석 결과 조회"""
    try:
        print(f"[DEBUG] 분석 조회 시작 - file_id: {file_id}")
        supabase = get_supabase()
        
        # DB에서 분석 결과 조회
        response = supabase.table('uploaded_files')\
            .select('analysis_result')\
            .eq('id', file_id)\
            .single()\
            .execute()
        
        print(f"[DEBUG] DB 응답: {response}")
        
        if not response.data:
            print(f"[DEBUG] 파일을 찾을 수 없음")
            return {"success": False, "error": "파일을 찾을 수 없습니다"}
        
        analysis_result = response.data.get('analysis_result')
        print(f"[DEBUG] analysis_result 타입: {type(analysis_result)}")
        print(f"[DEBUG] analysis_result 길이: {len(str(analysis_result)) if analysis_result else 0}")
        
        if not analysis_result:
            print(f"[DEBUG] 분석 결과가 None이거나 비어있음")
            return {"success": False, "error": "분석 결과를 찾을 수 없습니다"}
        
        # 분석 결과는 이미 JSON 형식으로 저장되어 있음
        print(f"[DEBUG] 분석 결과 반환 성공")
        return {"success": True, "data": analysis_result}
    except Exception as e:
        print(f"❌ 분석 결과 조회 오류: {e}")
        traceback.print_exc()
        return {"success": False, "error": str(e)}

@router.delete("/files/{file_id}")
def delete_file(file_id: str):
    """파일 삭제 (Storage + DB)"""
    try:
        supabase = get_supabase()
        
        # 삭제할 파일 정보 조회
        response = supabase.table('uploaded_files')\
            .select('*')\
            .eq('id', file_id)\
            .single()\
            .execute()
        
        if response.data:
            file_path = response.data.get('file_path')
            
            # 1. Storage에서 삭제 시도
            if file_path:
                try:
                    supabase.storage.from_('circuit-files').remove([file_path])
                except Exception as storage_error:
                    print(f"⚠️ Storage 삭제 실패 (DB만 삭제 진행): {storage_error}")
        
        # 2. DB에서 삭제
        supabase.table('uploaded_files').delete().eq('id', file_id).execute()
        
        return {"success": True, "message": "파일이 삭제되었습니다"}
    except Exception as e:
        print(f"❌ 파일 삭제 오류: {e}")
        return {"success": False, "error": str(e)}