import ast
import tempfile

code = """
class BaseInterface:
    pass

class Implementation(BaseInterface):
    def method(self):
        pass
"""

# Write to temp file
with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
    f.write(code)
    temp_path = f.name

print(f"Temp file: {temp_path}")

# Parse and analyze
with open(temp_path, 'r', encoding='utf-8') as f:
    source = f.read()

tree = ast.parse(source)

print("\nUsing ast.walk():")
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef):
        print(f"Found class: {node.name}")
        print(f"  Bases: {[b.id if isinstance(b, ast.Name) else str(b) for b in node.bases]}")

print("\nUsing tree.body:")
for node in tree.body:
    if isinstance(node, ast.ClassDef):
        print(f"Found class: {node.name}")
        print(f"  Bases: {[b.id if isinstance(b, ast.Name) else str(b) for b in node.bases]}")

# Clean up
import os
os.unlink(temp_path)
