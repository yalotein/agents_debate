#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 重定向所有输出到文件
import io
sys.stdout = io.TextIOWrapper(open('/tmp/feishu_debug.log', 'w', buffering=1), encoding='utf-8')
sys.stderr = sys.stdout

# 现在导入并运行 debug 客户端
import importlib.util
spec = importlib.util.spec_from_file_location("run_longpoll_debug", "examples/run_longpoll_debug.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
