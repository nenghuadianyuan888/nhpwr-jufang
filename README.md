# 生成器源码（局放电源站 jufang.nhpwr.com）

本分支只存放静态站生成器，不参与 Pages 发布。main 分支是构建产物（站点本身）。

- `generator/build.py`：构建整站；环境变量 `JF_OUT` 指定输出目录，`JF_LANG=both|zh|en` 指定语言。
- `generator/make_daily.py --n 10`：生成当日增量文章，写入 `generator/daily.json`。
- `generator/indexnow.py /tmp/new.json`：把新 URL 提交 IndexNow。

每日自动发布由 main 分支的 `.github/workflows/daily.yml` 驱动：checkout main → checkout gen → 生成 → 构建 → 推送 main → 回写 daily.json 到本分支 → IndexNow。
