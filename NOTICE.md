# 素材与依赖

## 角色与场景

- GPT、GLM（智谱）、Gemini、Kimi、Claude、DeepSeek、Qwen 的三视图分别来自用户在本次会话中按上述顺序上传的 7 份 JPG，保存在对应 skins 目录。图中署名为抖音号 85859025965。用户给出的[作品链接](https://v.douyin.com/VKP0OAIctZ8/)在本次环境中无法完整查看，实际取材于上传图片。
- 七套形象均为同人参考。游戏和人物设定不代表任何模型厂商。未独立核验原作者的授权范围，公开发布或商用之前请确认图片及改编使用许可。
- [Grok 三视图](skins/Grok/views.png) 根据项目提供的金发双马尾、星冠与蝠翼发饰的同人半身图绘制。侧面、背面及原图未展示的裙摆、袜靴由本项目补全。
- [豆包三视图](skins/Doubao/views.png) 参考[豆包在 App Store 的应用头像](https://apps.apple.com/cn/app/id6459478672)中的偏分短发、红围巾和深色上衣。通讯耳机、制服与靴子为游戏角色设计，整套形象为非官方 Q 版创作。
- 上述两套三视图、assets 下的组合角色图集和会议场景、maps/orbit/deck.png 飞船底图使用内置图像生成工具制作。主菜单插画使用上传的 DeepSeek、GPT、Gemini 三视图作角色参考重新绘制。
- 名牌、视野、活动标记、登舰桥、雷达图标及操作提示由代码渲染。点击、警报和结算提示音由程序合成。游戏没有嵌入外部音乐或其他游戏的美术资产。
- 界面使用本机已有的微软雅黑、Bahnschrift 及后备字体，未打包 Windows 字体。

## 运行库

Python 3.12、pygame-ce / SDL2、HTTPX 和依赖、pywin32、SQLite、Tk 文件选择组件随 Windows 目录包分发。构建工具使用 PyInstaller，测试使用 pytest。版本见源码 requirements.txt。已提取许可文本位于发行包 licenses 文件夹。pygame-ce 以可替换的库形式置于 _internal，相关源码可查看 [pygame-ce 项目](https://github.com/pygame-community/pygame-ce)。

## 接口资料

实现时参考 [DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/)、[OpenAI](https://platform.openai.com/docs/api-reference/chat/create)、[Claude](https://platform.claude.com/docs/en/api/messages/create)、[百炼](https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope)、[xAI](https://docs.x.ai/)、[智谱](https://docs.bigmodel.cn/cn/guide/develop/openai/introduction)、[火山方舟](https://www.volcengine.com/docs/82379/1330626)、[Gemini](https://ai.google.dev/gemini-api/docs/openai)、[Kimi](https://platform.moonshot.cn/docs/guide/start-using-kimi-api) 的接口资料。接入范围和联网验证情况见 docs/verification.md。
