# hmtv-source-doctor

自动验证并合并中国香港/澳门/台湾直播源，供定制版 FongMi/TV 使用。

## 订阅地址

`https://cdn.jsdelivr.net/gh/garywang0610/hmtv-source-doctor@main/live.m3u`（国内直连；raw.githubusercontent.com 国内常不通）

## 工作机制

- 每天北京时间 06:00 自动运行，也可在 Actions 页手动触发。
- 拉取 3 个上游源，按频道名去重，并发测活，剔除失效和 `[geo-blocked]` 条目。
- 只把可用频道覆盖写入 `live.m3u`；测活数量不足时保留上次结果，不写空列表。
- `status.json` 记录更新时间、各上游状态、保留/剔除数量。

## 说明

本项目只保存公开直播流链接，不托管、不转播任何节目内容。上游源失效或版权方限制可能导致部分频道无法播放。
