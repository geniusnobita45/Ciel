import tempfile
import os
from audit.infrastructure.code_analyzer import CodeAnalysisEngine

analyzer = CodeAnalysisEngine()

# Create temp file
with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
    temp_path = f.name

code = """
class BaseInterface:
    pass

class Implementation(BaseInterface):
    def method(self):
        pass
"""
with open(temp_path, 'w', encoding='utf-8') as f:
    f.write(code)

print(f"Temp file: {temp_path}")
print(f"File exists: {os.path.exists(temp_path)}")

# Read back to verify
with open(temp_path, 'r', encoding='utf-8') as f:
    content = f.read()
    print(f"\nFile content:\n{content}")

class_path = f"{temp_path}:Implementation"
print(f"\nClass path: {class_path}")

result = analyzer.verify_interface_implementation(class_path, "BaseInterface")
print(f"Result: {result}")

# Clean up
os.unlink(temp_path)
