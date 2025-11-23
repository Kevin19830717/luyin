import os
import shutil
import zipfile

def package_django_project(mysite2):
    # 创建临时目录
    temp_dir = 'temp_package_dir'
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)

    # 复制项目文件到临时目录（排除不需要的文件和目录）
    shutil.copytree(mysite2, os.path.join(temp_dir, mysite2), ignore=shutil.ignore_patterns('.pyc', '__pycache__', 'migrations/*', 'migrations/__init__.py','a.py','b.py','c.py','qwe.py'))

    # 创建zip文件并添加临时目录中的内容
    with zipfile.ZipFile(mysite2 + '.zip', 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, temp_dir)
                zipf.write(file_path, arcname)

    # 删除临时目录
    shutil.rmtree(temp_dir)

if __name__ == '__main__':
    project_name ='luyinji'
    package_django_project(project_name)