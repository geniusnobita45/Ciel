import tempfile
import os
import ast
from pathlib import Path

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

# Simulate what the function does
class_path = f"{temp_path}:Implementation"
interface = "BaseInterface"

file_path_str, class_name = class_path.split(':', 1)
print(f"File path string: {file_path_str}")
print(f"Class name: {class_name}")

file_path_obj = Path(file_path_str)
print(f"Path object: {file_path_obj}")
print(f"Is absolute: {file_path_obj.is_absolute()}")
print(f"Exists: {file_path_obj.exists()}")
print(f"Is file: {file_path_obj.is_file()}")

# Read and parse
with open(file_path_obj, 'r', encoding='utf-8') as f:
    source_code = f.read()

tree = ast.parse(source_code, filename=str(file_path_obj))

# Find class using ast.walk
found = False
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef) and node.name == class_name:
        print(f"\nFound class {class_name} via ast.walk")
        for base in node.bases:
            print(f"  Base type: {type(base)}")
            if isinstance(base, ast.Name):
                print(f"    Base.id: {base.id}")
                if base.id == interface:
                    print(f"    MATCH!")
                    found = True

print(f"\nFinal result: {found}")

# Clean up
os.unlink(temp_path)
