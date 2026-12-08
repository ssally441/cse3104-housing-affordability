# Nick Wu 模块交接说明

## 先看这里

此文件夹是可独立上传、可复跑的 ACS 收入清洗与 Zillow–ACS 地理匹配模块。保留整个文件夹结构，不要只上传单个 CSV。解压后在 `Nick_ACS` 文件夹运行：

```bash
python3 src/clean_acs.py
```

不需要安装第三方 Python 库，也不需要 Census API key。`data/raw/` 是下载时保存的原始快照，请勿手工修改。程序重新生成 `data/interim/`、`data/processed/` 和 `reports/nick_validation.json` 中的相关结果。

## 给队友的文件

| 队友 | 先用哪些文件 | 交接重点 |
|---|---|---|
| Sally | `data/interim/geography_crosswalk.csv`、`data/processed/income_annual_2019_2024.csv` | 住房表先按 Zillow ID 和适用年份区间连接 crosswalk，再按 CBSA + year 左连接收入；不能只按 Zillow ID 连接，否则会重复两倍。2020 年收入保持空值。 |
| Tina | `data/interim/provisional_fixed100_stable_candidates.csv`、`data/processed/provisional_fixed100_income_5years.csv`、`data/processed/top100_income_coverage.csv` | 前两个是地理筛选后的固定 100 地区**候选**；最后一个是 Cindy 原前 100 名的收入覆盖及审核状态，可做敏感性对照。需要团队确定地理筛选规则后再发布正式排名。 |
| Cindy | `data/interim/geography_crosswalk_top100.csv`、`reports/nick_handoff.md` | 协助核查 28 个边界变化地区和 10 个 Zillow 旧标签差异；住房原表继续保持 Zillow RegionID 主键。 |
| 全组 | `reports/progress_report_draft.md`、`README.md` | 报告草稿只包含已核实的 Cindy 与 Nick 工作；Sally、Tina 补入实际完成内容后再排版提交。README 说明数据来源、字段、假设和限制。 |

## 目前完成和待确认

- 2019、2021–2024 ACS 1-Year B19013 清洗完成：1,962 条唯一的 Metro–year 收入记录。
- Cindy 原前 100 个 Zillow 候选均成功对应到 ACS，五年收入覆盖共 500 条。
- Census 官方 2020→2023 CBSA 关系核对后，原前 100 名只有 72 个通过暂定的双向 99% 土地面积重合规则；另 28 个被标记。Cleveland 的 CBSA 从 17460 改为 17410。
- 已准备 100 地区固定样本候选：72 个原前 100 名加 28 个住房、收入覆盖合格的替补。
- 99% 是项目筛选假设，不是 Census 标准。2019→2020 边界可比性和现有 Zillow 时间序列的边界版本仍未确认，因此固定样本应称为“候选”。

## 建议的团队决定

1. 确认是否采用双向 99% 土地面积重合规则，以及如何描述剩余地理限制。
2. Sally 用已选定的固定样本连接住房、收入与利率，记录连接前后行数、重复键和缺失数。
3. Tina 以最终确认的样本重新生成指标和图；2020 年所有依赖收入的指标留空。
4. 各人把实际完成的代码、结果和问题补入进度报告，再由 Nick 整合为一页。
