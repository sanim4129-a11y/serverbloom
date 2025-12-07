#!/usr/bin/env python3
"""
Code Block Extractor and Project Organizer
Extracts code blocks from documentation and organizes them into proper project structures.
"""

import re
import os
import json
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import argparse

class CodeBlockExtractor:
    def __init__(self):
        self.code_blocks = []
        self.current_file = None
        self.current_language = None
        self.current_content = []
        
    def extract_from_file(self, file_path: Path) -> List[Dict]:
        """Extract all code blocks from a markdown or text file."""
        print(f"📖 Reading file: {file_path}")
        
        try:
            content = file_path.read_text(encoding='utf-8')
            return self.extract_from_content(content, str(file_path))
        except Exception as e:
            print(f"❌ Error reading {file_path}: {e}")
            return []
    
    def extract_from_content(self, content: str, source_name: str = "documentation") -> List[Dict]:
        """Extract code blocks from content string."""
        self.code_blocks = []
        lines = content.split('\n')
        in_code_block = False
        current_block = {}
        
        for i, line in enumerate(lines):
            # Check for code block start
            code_match = re.match(r'^```(\w+)', line)
            if code_match and not in_code_block:
                in_code_block = True
                current_block = {
                    'language': code_match.group(1),
                    'content': [],
                    'line_number': i + 1,
                    'source': source_name
                }
            # Check for code block end
            elif line.strip() == '```' and in_code_block:
                in_code_block = False
                if current_block['content']:
                    self._process_code_block(current_block)
                current_block = {}
            # Inside code block
            elif in_code_block:
                current_block['content'].append(line)
            # Check for file path comments (like # File: path/to/file)
            elif not in_code_block:
                file_match = re.match(r'^#\s*File:\s*(.+)', line)
                if file_match:
                    self.current_file = file_match.group(1).strip()
        
        return self.code_blocks
    
    def _process_code_block(self, block: Dict):
        """Process a complete code block and extract file information."""
        content = '\n'.join(block['content'])
        
        # Try to extract filename from content (look for common patterns)
        filename = self._extract_filename(content, block['language'])
        
        if filename:
            self.code_blocks.append({
                'filename': filename,
                'language': block['language'],
                'content': content,
                'source': block['source'],
                'line_number': block['line_number']
            })
            print(f"  📄 Found: {filename} ({block['language']})")
    
    def _extract_filename(self, content: str, language: str) -> Optional[str]:
        """Extract filename from code block content."""
        lines = content.split('\n')
        
        # Pattern 1: Look for file path comments
        for line in lines[:5]:  # Check first few lines
            file_patterns = [
                r'^#\s*File:\s*(.+)',
                r'^//\s*File:\s*(.+)',
                r'^--\s*File:\s*(.+)',
                r'^#\s*Path:\s*(.+)',
            ]
            
            for pattern in file_patterns:
                match = re.match(pattern, line)
                if match:
                    return match.group(1).strip()
        
        # Pattern 2: Use the current_file if set
        if self.current_file:
            filename = self.current_file
            self.current_file = None  # Reset for next block
            return filename
        
        # Pattern 3: Generate filename based on language and content
        return self._generate_filename(content, language)
    
    def _generate_filename(self, content: str, language: str) -> str:
        """Generate a filename based on content analysis."""
        # Map languages to extensions
        extensions = {
            'python': 'py',
            'javascript': 'js',
            'jsx': 'jsx',
            'typescript': 'ts',
            'tsx': 'tsx',
            'java': 'java',
            'html': 'html',
            'css': 'css',
            'json': 'json',
            'yaml': 'yml',
            'yml': 'yml',
            'sql': 'sql',
            'bash': 'sh',
            'shell': 'sh',
            'rust': 'rs',
            'go': 'go',
            'php': 'php',
            'ruby': 'rb',
            'c': 'c',
            'cpp': 'cpp',
            'csharp': 'cs',
            'markdown': 'md',
            'dockerfile': 'Dockerfile'
        }
        
        ext = extensions.get(language, 'txt')
        lines = content.split('\n')
        
        # Try to find a descriptive name from content
        for line in lines:
            # Look for class/function definitions
            class_match = re.match(r'^(class|def|function)\s+(\w+)', line)
            if class_match:
                return f"{class_match.group(2)}.{ext}"
            
            # Look for component names in React
            component_match = re.match(r'^(const|function|class)\s+(\w+)\s*[=({]', line)
            if component_match:
                return f"{component_match.group(2)}.{ext}"
        
        # Fallback: generic name with counter
        return f"code_block_{len(self.code_blocks) + 1}.{ext}"

class ProjectOrganizer:
    def __init__(self, output_dir: str = "organized_projects"):
        self.output_dir = Path(output_dir)
        self.projects = {}
        
    def organize_code_blocks(self, code_blocks: List[Dict], project_name: str = "extracted_project") -> Path:
        """Organize extracted code blocks into a proper project structure."""
        print(f"\n🏗️  Organizing {len(code_blocks)} files into project: {project_name}")
        
        # Analyze code blocks to determine project type
        project_type = self._analyze_project_type(code_blocks)
        print(f"  📊 Detected project type: {project_type}")
        
        # Create project directory
        project_dir = self.output_dir / project_name
        self._create_project_structure(project_dir, project_type, code_blocks)
        
        # Write files
        for block in code_blocks:
            self._write_code_file(project_dir, block)
        
        # Generate configuration files
        self._generate_config_files(project_dir, project_type, code_blocks)
        
        print(f"✅ Project organized at: {project_dir}")
        return project_dir
    
    def _analyze_project_type(self, code_blocks: List[Dict]) -> str:
        """Analyze code blocks to determine project type."""
        languages = set()
        frameworks = set()
        
        for block in code_blocks:
            languages.add(block['language'])
            
            # Detect frameworks from content
            content_lower = block['content'].lower()
            if 'flask' in content_lower or 'pytest' in content_lower:
                frameworks.add('flask')
            if 'react' in content_lower or 'jsx' in block['language']:
                frameworks.add('react')
            if 'express' in content_lower:
                frameworks.add('express')
            if 'django' in content_lower:
                frameworks.add('django')
            if 'vue' in content_lower:
                frameworks.add('vue')
            if 'angular' in content_lower:
                frameworks.add('angular')
        
        # Determine project type
        if 'flask' in frameworks and 'react' in frameworks:
            return 'flask_react_fullstack'
        elif 'flask' in frameworks:
            return 'flask_backend'
        elif 'react' in frameworks:
            return 'react_frontend'
        elif 'express' in frameworks:
            return 'node_backend'
        elif 'django' in frameworks:
            return 'django_backend'
        elif len(languages) == 1:
            return f"{list(languages)[0]}_project"
        else:
            return 'multi_language_project'
    
    def _create_project_structure(self, project_dir: Path, project_type: str, code_blocks: List[Dict]):
        """Create appropriate directory structure based on project type."""
        if project_dir.exists():
            shutil.rmtree(project_dir)
        project_dir.mkdir(parents=True)
        
        structures = {
            'flask_react_fullstack': {
                'backend': {
                    'src': {
                        'app': ['__init__.py', 'models', 'routes', 'services', 'utils'],
                        'tests': ['unit', 'integration', 'conftest.py']
                    },
                    'requirements.txt': None
                },
                'frontend': {
                    'src': {
                        'components': ['common', 'pages', 'layout'],
                        'hooks': [],
                        'utils': [],
                        'App.jsx': None,
                        'main.jsx': None
                    },
                    'tests': ['unit', 'integration', 'e2e'],
                    'package.json': None
                },
                'README.md': None
            },
            'flask_backend': {
                'src': {
                    'app': ['__init__.py', 'models', 'routes', 'services', 'utils'],
                    'tests': ['unit', 'integration', 'conftest.py']
                },
                'requirements.txt': None,
                'README.md': None
            },
            'react_frontend': {
                'src': {
                    'components': ['common', 'pages', 'layout'],
                    'hooks': [],
                    'utils': [],
                    'App.jsx': None,
                    'main.jsx': None
                },
                'tests': ['unit', 'integration', 'e2e'],
                'package.json': None,
                'README.md': None
            },
            'node_backend': {
                'src': ['controllers', 'models', 'routes', 'middleware'],
                'tests': ['unit', 'integration'],
                'package.json': None,
                'README.md': None
            }
        }
        
        structure = structures.get(project_type, {})
        self._create_directories(project_dir, structure)
    
    def _create_directories(self, base_dir: Path, structure: Dict):
        """Recursively create directory structure."""
        for name, content in structure.items():
            path = base_dir / name
            if content is None:  # This is a file
                path.touch()
            else:  # This is a directory
                path.mkdir(exist_ok=True)
                if isinstance(content, dict):
                    self._create_directories(path, content)
                elif isinstance(content, list):
                    for subdir in content:
                        (path / subdir).mkdir(exist_ok=True)
    
    def _write_code_file(self, project_dir: Path, code_block: Dict):
        """Write a code block to its appropriate location."""
        filename = code_block['filename']
        
        # Determine the best location for this file
        destination = self._determine_file_location(project_dir, code_block)
        
        if destination:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(code_block['content'])
            print(f"  📝 Wrote: {destination.relative_to(project_dir)}")
        else:
            # Fallback: place in root
            fallback_path = project_dir / filename
            fallback_path.write_text(code_block['content'])
            print(f"  📝 Wrote: {filename} (root)")
    
    def _determine_file_location(self, project_dir: Path, code_block: Dict) -> Optional[Path]:
        """Determine the best location for a file based on its content and name."""
        filename = code_block['filename']
        content = code_block['content']
        language = code_block['language']
        
        # Test files go to tests directory
        if any(pattern in filename.lower() for pattern in ['test', 'spec', '.test.', '_test']):
            if language == 'python':
                return project_dir / 'src' / 'tests' / filename
            else:
                return project_dir / 'tests' / filename
        
        # Configuration files
        if any(pattern in filename.lower() for pattern in ['package.json', 'requirements.txt', 'dockerfile', '.env']):
            return project_dir / filename
        
        # Python files
        if language == 'python':
            if 'model' in filename.lower():
                return project_dir / 'src' / 'app' / 'models' / filename
            elif 'route' in filename.lower() or 'view' in filename.lower():
                return project_dir / 'src' / 'app' / 'routes' / filename
            elif 'service' in filename.lower():
                return project_dir / 'src' / 'app' / 'services' / filename
            elif 'util' in filename.lower():
                return project_dir / 'src' / 'app' / 'utils' / filename
            else:
                return project_dir / 'src' / 'app' / filename
        
        # JavaScript/React files
        if language in ['javascript', 'jsx']:
            if 'component' in filename.lower():
                return project_dir / 'src' / 'components' / filename
            elif 'hook' in filename.lower():
                return project_dir / 'src' / 'hooks' / filename
            elif 'util' in filename.lower():
                return project_dir / 'src' / 'utils' / filename
            else:
                return project_dir / 'src' / filename
        
        # Default location
        return project_dir / filename
    
    def _generate_config_files(self, project_dir: Path, project_type: str, code_blocks: List[Dict]):
        """Generate necessary configuration files."""
        print("  ⚙️  Generating configuration files...")
        
        if project_type in ['flask_backend', 'flask_react_fullstack']:
            self._generate_requirements_txt(project_dir, code_blocks)
        
        if project_type in ['react_frontend', 'flask_react_fullstack']:
            self._generate_package_json(project_dir, code_blocks)
        
        self._generate_readme(project_dir, project_type, code_blocks)
        self._generate_gitignore(project_dir, code_blocks)
    
    def _generate_requirements_txt(self, project_dir: Path, code_blocks: List[Dict]):
        """Generate Python requirements.txt."""
        requirements = [
            "Flask==2.3.3",
            "python-dotenv==1.0.0",
            "pytest==7.4.2",
            "pytest-mock==3.11.1"
        ]
        
        # Add SQLAlchemy if models are detected
        for block in code_blocks:
            if 'sqlalchemy' in block['content'].lower() or 'db.model' in block['content'].lower():
                requirements.append("Flask-SQLAlchemy==3.0.5")
                requirements.append("psycopg2-binary==2.9.7")
                break
        
        requirements_path = project_dir / 'requirements.txt'
        requirements_path.write_text('\n'.join(requirements))
        print(f"    📄 Generated: requirements.txt")
    
    def _generate_package_json(self, project_dir: Path, code_blocks: List[Dict]):
        """Generate package.json for React/Node projects."""
        package_data = {
            "name": "frontend",
            "private": True,  # Fixed: true -> True
            "version": "0.0.0",
            "type": "module",
            "scripts": {
                "dev": "vite",
                "build": "vite build",
                "test:unit": "jest",
                "test:e2e": "cypress open"
            },
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0"
            },
            "devDependencies": {
                "@testing-library/react": "^14.1.2",
                "@testing-library/jest-dom": "^6.2.0",
                "@vitejs/plugin-react": "^4.2.0",
                "jest": "^29.7.0",
                "vite": "^5.0.0",
                "cypress": "^13.6.1"
            }
        }
        
        # Add axios if API calls are detected
        for block in code_blocks:
            if 'axios' in block['content'] or 'fetch' in block['content']:
                package_data["dependencies"]["axios"] = "^1.6.2"
                break
        
        package_path = project_dir / 'package.json'
        package_path.write_text(json.dumps(package_data, indent=2))
        print(f"    📄 Generated: package.json")
    
    def _generate_readme(self, project_dir: Path, project_type: str, code_blocks: List[Dict]):
        """Generate README.md."""
        readme_content = f"""# {project_type.replace('_', ' ').title()}

This project was automatically generated from extracted code blocks.

## Project Structure

The project contains {len(code_blocks)} code files organized into a proper structure.

## Generated Files

"""
        
        for block in code_blocks:
            readme_content += f"- `{block['filename']}` ({block['language']})\n"
        
        readme_content += """
## Setup

See the generated configuration files for setup instructions.
"""
        
        readme_path = project_dir / 'README.md'
        readme_path.write_text(readme_content)
        print(f"    📄 Generated: README.md")
    
    def _generate_gitignore(self, project_dir: Path, code_blocks: List[Dict]):
        """Generate .gitignore file."""
        gitignore_content = """# Python
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
env/
venv/

# Node.js
node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
"""
        
        gitignore_path = project_dir / '.gitignore'
        gitignore_path.write_text(gitignore_content)
        print(f"    📄 Generated: .gitignore")
    
    def create_project_report(self, project_dir: Path) -> str:
        """Create a comprehensive report of the organized project."""
        report = [
            "PROJECT ORGANIZATION REPORT",
            "=" * 40,
            f"Project: {project_dir.name}",
            f"Location: {project_dir}",
            "",
            "FILES AND STRUCTURE:",
            "-" * 20,
            ""
        ]
        
        def add_structure(path: Path, indent: int = 0):
            for item in sorted(path.iterdir()):
                if item.is_dir():
                    report.append("  " * indent + f"📁 {item.name}/")
                    add_structure(item, indent + 1)
                else:
                    report.append("  " * indent + f"📄 {item.name}")
        
        add_structure(project_dir)
        
        # Count files by type
        py_files = list(project_dir.rglob("*.py"))
        js_files = list(project_dir.rglob("*.js"))
        jsx_files = list(project_dir.rglob("*.jsx"))
        test_files = list(project_dir.rglob("*test*"))
        
        report.extend([
            "",
            "STATISTICS:",
            "-" * 20,
            f"Total files: {sum(1 for _ in project_dir.rglob('*') if _.is_file())}",
            f"Python files: {len(py_files)}",
            f"JavaScript files: {len(js_files)}",
            f"JSX files: {len(jsx_files)}",
            f"Test files: {len(test_files)}",
            "",
            "Generated configuration files:",
            "- requirements.txt" if (project_dir / 'requirements.txt').exists() else "",
            "- package.json" if (project_dir / 'package.json').exists() else "",
            "- README.md",
            "- .gitignore"
        ])
        
        return '\n'.join([line for line in report if line])

def main():
    parser = argparse.ArgumentParser(description='Extract code blocks from documentation and organize into projects')
    parser.add_argument('input_files', nargs='+', help='Input markdown/text files to extract code from')
    parser.add_argument('--output', '-o', default='organized_projects', help='Output directory for organized projects')
    parser.add_argument('--name', '-n', help='Project name (default: based on input files)')
    parser.add_argument('--report', '-r', action='store_true', help='Generate project report')
    
    args = parser.parse_args()
    
    # Initialize extractor and organizer
    extractor = CodeBlockExtractor()
    organizer = ProjectOrganizer(args.output)
    
    all_code_blocks = []
    
    # Extract code blocks from all input files
    for input_file in args.input_files:
        file_path = Path(input_file)
        if file_path.exists():
            code_blocks = extractor.extract_from_file(file_path)
            all_code_blocks.extend(code_blocks)
        else:
            print(f"⚠️  File not found: {input_file}")
    
    if not all_code_blocks:
        print("❌ No code blocks found in input files!")
        return
    
    print(f"\n🎯 Extracted {len(all_code_blocks)} code blocks total")
    
    # Determine project name
    project_name = args.name
    if not project_name and args.input_files:
        # Use first input file name as project name
        project_name = Path(args.input_files[0]).stem + "_project"
    
    # Organize code blocks into project
    project_dir = organizer.organize_code_blocks(all_code_blocks, project_name)
    
    # Generate report if requested
    if args.report:
        report = organizer.create_project_report(project_dir)
        print("\n" + report)
        
        # Save report to file
        report_file = project_dir / "organization_report.txt"
        report_file.write_text(report)
        print(f"\n📊 Detailed report saved to: {report_file}")

if __name__ == "__main__":
    main()