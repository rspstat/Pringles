from fastapi import APIRouter, HTTPException
from app.database.supabase_db import get_supabase

router = APIRouter(tags=["storage"])

@router.get("/storage/files")
async def get_storage_files():
    """DB에서 모든 파일 조회"""
    try:
        supabase = get_supabase()
        
        print("=== 저장소 파일 조회 시작 ===")
        
        # DB에서 파일 목록 가져오기
        response = supabase.table('uploaded_files')\
            .select('*')\
            .order('uploaded_at', desc=True)\
            .execute()
        
        files = []
        for file in response.data:
            files.append({
                'id': file.get('id'),
                'name': file.get('file_name'),
                'display_name': file.get('file_name'),
                'file_url': file.get('storage_url'),
                'file_content': file.get('file_content'),  # 텍스트 내용
                'file_type': file.get('file_type'),
                'file_size': file.get('file_size'),
                'uploaded_at': file.get('uploaded_at'),
                'room_id': file.get('room_id')
            })
        
        print(f"✅ 총 {len(files)}개 파일 조회됨")
        return {"success": True, "data": files}
    except Exception as e:
        print(f"❌ 파일 조회 오류: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e), "data": []}

@router.get("/storage/files/{file_id}/content")
async def get_file_content(file_id: str):
    """파일 내용 조회"""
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
        
        # DB에 텍스트 내용이 있으면 반환
        if response.data.get('file_content'):
            return {"success": True, "content": response.data.get('file_content')}
        
        # 없으면 Storage에서 다운로드
        file_url = response.data.get('storage_url')
        if file_url:
            import requests
            file_response = requests.get(file_url)
            
            if file_response.status_code == 200:
                try:
                    content = file_response.content.decode('utf-8')
                except:
                    try:
                        content = file_response.content.decode('cp949')
                    except:
                        content = "이 파일은 텍스트로 표시할 수 없습니다."
                
                return {"success": True, "content": content}
        
        return {"success": False, "error": "파일 내용을 불러올 수 없습니다"}
    except Exception as e:
        print(f"❌ 파일 내용 조회 오류: {e}")
        return {"success": False, "error": str(e)}

@router.delete("/storage/files/{file_id}")
async def delete_file(file_id: str):
    """파일 삭제 (Storage + DB)"""
    try:
        supabase = get_supabase()
        
        # DB에서 파일 정보 가져오기
        response = supabase.table('uploaded_files')\
            .select('*')\
            .eq('id', file_id)\
            .single()\
            .execute()
        
        if response.data:
            file_path = response.data.get('file_path')
            
            # Storage에서 삭제
            if file_path:
                try:
                    supabase.storage.from_('circuit-files').remove([file_path])
                    print(f"✅ Storage에서 삭제: {file_path}")
                except Exception as storage_error:
                    print(f"Storage 삭제 실패: {storage_error}")
        
        # DB에서 삭제
        supabase.table('uploaded_files').delete().eq('id', file_id).execute()
        print(f"✅ DB에서 삭제: {file_id}")
        
        return {"success": True, "message": "파일이 삭제되었습니다"}
    except Exception as e:
        print(f"❌ 파일 삭제 오류: {e}")
        return {"success": False, "error": str(e)}