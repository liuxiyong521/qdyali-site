# 青岛雅丽咨询 · 企业官网与资讯智能体

青岛雅丽咨询有限公司的企业官网 + 行业资讯站点。内容覆盖：

- **体系认证**：ISO9001、ISO14001、ISO45001、IATF 16949、ISO 22163 等
- **项目申报**：工信、科技、发改等部门的专精特新、小巨人、智能工厂、高企等
- **政策解读**：制造业转型升级、高企运维等
- **公司动态**：雅丽咨询的宣传与最新动态

## 目录结构

```
├── content/              资讯文章（Markdown，含 front-matter）
├── site/                 构建后的静态网站（GitHub Pages 直接托管）
├── build.py              Markdown → HTML 构建脚本（零第三方依赖）
├── site/assets/          样式与脚本
└── .github/workflows/    GitHub Actions：push 后自动构建并部署 Pages
```

## 如何更新内容（只需三步）

1. 在 `content/` 下新建 Markdown 文章，文件开头带 front-matter：

   ```markdown
   ---
   title: 文章标题
   date: 2026-12-29
   category: iso          # iso / project / policy / company
   tags: [ISO9001, 质量管理]
   summary: 一句话摘要
   ---
   正文……
   ```

   `category` 四选一：`iso`（体系认证）、`project`（项目申报）、`policy`（政策解读）、`company`（公司动态）。

2. 本地预览：运行 `python build.py`，在 `site/` 下直接用浏览器打开 `index.html` 查看。

3. 提交推送：`git add . && git commit -m "更新资讯" && git push`。GitHub Actions 会自动构建并部署到 GitHub Pages。

## 分类说明

| category | 栏目 | 内容方向 |
|---|---|---|
| iso | 体系认证 | ISO 各体系动态、认证实操、审核要点 |
| project | 项目申报 | 工信/科技/发改项目申报通知、条件梳理 |
| policy | 政策解读 | 制造业政策拆解、高企运维、加计扣除等 |
| company | 公司动态 | 雅丽咨询案例、活动、服务资讯 |

## 本地环境要求

仅需 Python 3.8+，无需安装任何第三方包。
