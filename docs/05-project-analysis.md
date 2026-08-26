# 项目分析与 Feature Discovery

## 1. Project Source 识别

Git 项目：
1. `git rev-parse --show-toplevel`
2. canonical remote URL
3. current commit
4. path

匹配优先级：stable remote/fingerprint > canonical path。路径变化但同 remote 时优先复用。

非 Git：workspace root + path fingerprint。

## 2. Project Index

保存：
- root/path/remote
- last analyzed commit
- structure summary
- major modules
- stack facts
- feature inventory
- feature evidence locations
- analysis limitations

Project Index 是机器缓存，不进入 `knowledge/`。

## 3. Feature Evidence

Feature 不能只由 README 推断。至少尽可能组合：
- Frontend page/route/action
- API route/controller
- Service/use case/domain layer
- Repository/model/schema
- Tests
- README/docs

对于不同项目形态，不强制每个 Feature 都具备所有层，但必须有足够代码证据形成输入→处理→输出链路。

## 4. 防幻觉规则

- 找不到实现证据：不得以确定口吻列为项目 Feature。
- 只有 README 声明但无代码：标记 `documented_unverified`，不要默认作为学习候选。
- 动态插件/生成代码导致无法追踪：明确 uncertainty。
- Feature Inventory 表达为“当前分析识别到的全部功能”，不要声称绝对完整。

## 5. 全部 Feature + 排序

部分学习模式必须展示当前扫描识别到的完整 Feature Inventory。对于大型项目，可分组/分页，但不能只隐藏低分项。

排序使用 Learning Value（high/medium/low + relative order），并显示一行学习闭环摘要。

## 6. 系统学习

不遍历全部 Feature。构建 Coverage Dimensions：
- Domain
- Architecture layer
- Async / Integration
- Data / Transaction
- Security / Permission
- Infrastructure / AI（若项目涉及）

选择最少代表 Cases 覆盖主要维度。默认可建议 5~8 个，但应按项目规模调整，不写死。
