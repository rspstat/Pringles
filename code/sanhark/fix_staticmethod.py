#!/usr/bin/env python3
"""
중복된 @staticmethod 제거
"""
import re

with open('backend/app/services/circuit_validator.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 패턴: @staticmethod가 연달아 나오는 경우
content = re.sub(r'@staticmethod\s+@staticmethod\s+def', '@staticmethod\n    def', content)

with open('backend/app/services/circuit_validator.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("✅ 중복된 @staticmethod 제거 완료")
