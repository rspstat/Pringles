#!/usr/bin/env python3
"""
로컬에서 Supabase 마이그레이션 실행
room_analysis 테이블 생성
"""

import os
from supabase import create_client, Client
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ 오류: SUPABASE_URL 또는 SUPABASE_KEY가 설정되지 않았습니다.")
    print("📝 .env 파일을 확인하세요:")
    print("   SUPABASE_URL=your_url")
    print("   SUPABASE_KEY=your_key")
    exit(1)

# Supabase 클라이언트 생성
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# 마이그레이션 SQL
migration_sql = """
-- Create room_analysis table to persist analysis results per chat room
CREATE TABLE IF NOT EXISTS room_analysis (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  room_id UUID NOT NULL UNIQUE,
  analysis_data JSONB NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  
  CONSTRAINT fk_room FOREIGN KEY (room_id) REFERENCES chat_rooms(id) ON DELETE CASCADE
);

-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_room_analysis_room_id ON room_analysis(room_id);

-- Enable Row Level Security
ALTER TABLE room_analysis ENABLE ROW LEVEL SECURITY;

-- Allow public access
CREATE POLICY "Allow public read access" ON room_analysis
  FOR SELECT USING (true);

CREATE POLICY "Allow public insert" ON room_analysis
  FOR INSERT WITH CHECK (true);

CREATE POLICY "Allow public update" ON room_analysis
  FOR UPDATE USING (true);

CREATE POLICY "Allow public delete" ON room_analysis
  FOR DELETE USING (true);

-- Create trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_room_analysis_timestamp()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS update_room_analysis_timestamp ON room_analysis;

CREATE TRIGGER update_room_analysis_timestamp
BEFORE UPDATE ON room_analysis
FOR EACH ROW
EXECUTE FUNCTION update_room_analysis_timestamp();
"""

try:
    print("🔄 Supabase 연결 중...")
    print(f"   URL: {SUPABASE_URL}")
    
    # SQL 실행
    print("📝 마이그레이션 SQL 실행 중...")
    
    # Supabase에는 직접 SQL 실행 메서드가 없으므로
    # REST API를 통해 실행해야 합니다
    import requests
    import json
    
    headers = {
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "apikey": SUPABASE_KEY
    }
    
    # PostgreSQL에 직접 쿼리 실행
    # Supabase는 PostgREST를 제공하지 않으므로
    # 대신 Python postgres 드라이버를 사용합니다
    
    import psycopg2
    from urllib.parse import urlparse
    
    # Supabase URL에서 연결 정보 추출
    parsed_url = urlparse(SUPABASE_URL)
    host = parsed_url.netloc.split(':')[0] if ':' in parsed_url.netloc else parsed_url.netloc
    
    # Supabase 표준 포트
    port = 5432
    database = "postgres"
    user = "postgres"
    password = SUPABASE_KEY.split('.')[0] if '.' in SUPABASE_KEY else SUPABASE_KEY
    
    print(f"🔌 PostgreSQL 연결 중... ({host}:{port})")
    
    conn = psycopg2.connect(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        sslmode="require"
    )
    
    cursor = conn.cursor()
    
    # SQL 분리 및 실행
    statements = [s.strip() for s in migration_sql.split(';') if s.strip()]
    
    for i, statement in enumerate(statements, 1):
        print(f"   [{i}/{len(statements)}] 실행 중...")
        cursor.execute(statement)
        conn.commit()
    
    cursor.close()
    conn.close()
    
    print("✅ 마이그레이션 완료!")
    print("✨ room_analysis 테이블이 생성되었습니다.")
    
except psycopg2.Error as e:
    print(f"❌ 데이터베이스 오류: {e}")
    exit(1)
except Exception as e:
    print(f"❌ 오류: {e}")
    print("\n💡 대안: Supabase 대시보드의 SQL Editor에서 수동으로 실행하세요.")
    exit(1)
