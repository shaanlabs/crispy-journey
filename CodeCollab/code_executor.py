import docker
import uuid
import os

class CodeExecutor:
    def __init__(self, docker_client):
        self.client = docker_client
        self.language_configs = {
            'python': {'image': 'python:3.9-slim', 'ext': 'py'},
            'javascript': {'image': 'node:14-alpine', 'ext': 'js'},
            'java': {'image': 'openjdk:11-slim', 'ext': 'java'}
        }
    
    def run(self, code, language):
        config = self.language_configs[language]
        container_name = f'code_exec_{uuid.uuid4().hex}'
        
        try:
            container = self.client.containers.run(
                config['image'],
                command=f'python /code/script.{config["ext"]}' if language == 'python' else f'node /code/script.{config["ext"]}',
                volumes={
                    '/tmp/code': {'bind': '/code', 'mode': 'rw'}
                },
                name=container_name,
                detach=True
            )
            
            logs = container.logs().decode()
            return {'output': logs, 'error': None}
            
        except Exception as e:
            return {'output': None, 'error': str(e)}
        
        finally:
            try:
                container.remove(force=True)
            except:
                pass
    
    def run_tests(self, code, test_cases):
        results = []
        for test in test_cases:
            modified_code = f"{code}\n\nprint(solution(*{test['input']}))"
            result = self.run(modified_code, 'python')
            results.append({
                'passed': result['output'].strip() == str(test['expected']),
                'output': result['output'],
                'expected': test['expected']
            })
        
        return {
            'all_passed': all(r['passed'] for r in results),
            'results': results
        }
