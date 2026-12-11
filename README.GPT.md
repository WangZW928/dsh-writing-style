# 个性化写作：ChatGPT / Codex 版

`GPT` 分支的 [openai-plugin](<openai-plugin>) 是独立的纯 Skill 插件。它沿用 DSH 版的写作档案，把起草、润色、复核和规则反馈合在一个[入口](<openai-plugin/skills/personal-writing-style/SKILL.md>)。每次只读对应任务和至多一个文体；起草、润色和复核中文正文时再读可读性规则。插件不依赖 DSH、MCP 或本机脚本。

## 本地 Codex

在当前仓库根目录配置 [本地插件目录](<.agents/plugins/marketplace.json>) 并安装：

```sh
codex plugin marketplace add .
codex plugin add wangzw-writing-style@wangzw-writing-tools
```

在新版 ChatGPT 桌面端的 Work / Codex 模式中，也可以从本地插件目录安装。安装后在 Codex 中用 `$` 选择技能，在支持插件的 ChatGPT 对话中用 `@` 选择「个性化写作」。例如：

> 按我的风格润色这段技术笔记。保留公式和适用条件，不把推测写成实测。

## ChatGPT 网页端

有插件上传权限的工作区可在管理后台的 **Plugins → Add → Upload plugin** 上传插件 ZIP。只上传下方命令生成的单插件包，不要上传仓库 ZIP。

```sh
python3 scripts/build-openai-plugin.py --zip outputs/wangzw-writing-style-openai-0.1.0.zip
```

也可以让工作区管理员在 **Plugins → Add → Import marketplace** 填仓库地址、留空 **Path**，将分支指定为 `GPT`。这条路径须等分支推送到 GitHub 后再用。参考[OpenAI 的 GitHub 插件导入指南](https://learn.chatgpt.com/docs/enterprise/plugin-management)。

## 更新规则

修改原有的提炼规则后运行 `python3 scripts/build-openai-plugin.py --sync`，把变更同步到插件参考文件；不带参数运行会检查清单、引用路径和内容是否一致。构建只读取固定的规则文件，ZIP 不含原始写作样本、历史分析、DSH 运行文件或构建脚本。
