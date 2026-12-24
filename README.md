# todo —— 命令行待办清单 · Todo CLI

一个用 Python 标准库写的命令行待办小程序，数据存在 JSON 文件里（默认 `~/.todo.json`，可用 `--file` 或环境变量 `TODO_FILE` 指定）。

## 用法

```bash
python todo.py add "买牛奶" "写周报"   # 添加待办
python todo.py add "交房租" --priority high   # 带优先级（low / medium / high，默认 medium）
python todo.py list                    # 查看未完成
python todo.py list --all              # 查看全部
python todo.py done 1                  # 标记第 1 项完成
python todo.py undone 1                # 取消完成
python todo.py remove 2                # 删除第 2 项
python todo.py clear                   # 清空
```

数据保存在一个 JSON 文件里，默认放在 `~/.todo.json`，也可以用 `--file <路径>` 或环境变量 `TODO_FILE` 指定。

## 测试

```bash
python -m unittest -v test_todo.py
```

来自项目任务
来自普通任务
renamed folder test
