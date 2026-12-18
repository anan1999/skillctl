# 更新 AI skills，保留你自己的修改

你替 skill 加了一條專案規則，但上游出了新版。直接複製可能把你的修改蓋掉。
skillctl 幫你看差異、擋下覆蓋，再讓你選擇保留或合併。

如果你已經有一些會自行修改的 skills，或在不同專案、不同 agent 之間使用，
這就是它要幫忙解決的問題。管理時才執行，不需要常駐服務。

## 先用範例試一次

已安裝 [uv](https://docs.astral.sh/uv/) 和 Git 的話，在任意資料夾執行下方指令。首次下載需要網路，試用本身只使用暫存範例，不需要設定 agent 或 API 金鑰。

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl try
```

看到六個 `[ok]` 和 `Trial passed`，表示已實測擋下覆蓋、保留雙方修改並復原原本的檔案。試用結束會清除暫存副本。

[其他試用方式](feedback.md) · [分享試用結果](https://github.com/anan1999/skillctl/issues/new?template=01-trial.yml) · [回報問題](https://github.com/anan1999/skillctl/issues/new?template=02-bug.yml) · [提出建議](https://github.com/anan1999/skillctl/issues/new?template=03-idea.yml)

## 比較 Codex 與 Pi

執行 `skillctl dashboard --demo-reports --open`，在「Token 前後對照」選 **Codex 與 Pi 實測**。內附 12 筆[公開實測紀錄](pi-review.json)，只讀取本機資料，不會呼叫模型。可切換三種輸入格式，比較每輪通過情形與輸入 Token，另看含輸出的總量。

本次兩邊各通過 6 次文字審查。Pi 停用工具與自動探索，兩邊的啟動內容不同，無法據此推估一般開發的節省比例。想實際執行可參考 [Pi 設定與限制](https://github.com/anan1999/agentctl/blob/main/docs/pi-adapter.md)。

## 串接其他 Harness

參考[自訂目標與執行證據](harness-v1.md)，可在共用技能目錄明確指定工具，並在管理頁對照同一份測資的兩組結果。

## 先看自己的專案

第一次使用可以直接在專案目錄執行下方指令。它只讀取專案中的技能，列出同名副本、版本差異與缺少來源的項目。點開副本就能看檔案與行級差異，不會寫入或啟用管理功能。

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl start --open
```

安裝後直接輸入 `skillctl` 就能查看終端摘要。想練習更新和復原可用 `skillctl dashboard --demo --open`。想先看[成效報表](dashboard.zh-TW.md#成效報表)，請執行 `skillctl dashboard --demo-reports --open`。兩種示範都使用臨時目錄。結束時按 Ctrl+C。

在使用 skills 的專案執行：

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl inspect .
```

這會唯讀列出專案內標準目錄和 `skills/` 的技能。同名副本會逐檔比對，即使沒有上游也能看出差異；指向已發現副本的連結會另外標示。有 `skillctl.lock.json` 時會分別比對專案鎖定內容與已記錄的上游快照。若顯示 `upstream unknown`，可加 `--source 路徑`，指向本機上游存放各 skill 子目錄的資料夾。加 `--json` 可取出逐檔差異。

若看到 `modified: SKILL.md`，在同一條 `inspect .` 指令後加 `--diff`，就能看到是哪條規則不同。`---` 與 `+++` 列出比較的兩邊；`-` 是參照內容，`+` 是目前副本的內容。可直接比對同名副本，也支援本機上游與 lockfile 內的快照。

## 在團隊的 PR 檢查 skills

如果 Claude 與 Codex 應共用相同規則，在已安裝 CLI 的專案環境執行 `skillctl inspect . --check copies`。若沿用上方的 `uvx` 指令，在 `inspect .` 後加上 `--check copies` 即可。同名副本有差異時，會列出檔名並回傳非零狀態。若專案已有 `skillctl.lock.json`，可改用 `--check pins` 檢查先前核准的內容。查無可比對的資料時，檢查會標示未完成。將範例 workflow 加進自己的 repo 後，每個 PR 都會執行相同檢查。[GitHub Actions 設定範例](pull-request-checks.md)

## 先花 30 秒看懂

準備 **Python 3.10+ 和 Git**。不用額外裝 Python 套件，也不用 API 金鑰。

如果你已經有 uv 和 Git，可以在可寫入的資料夾用一行試跑：

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl demo --open
```

只使用 Python 與 Git 也可以。從原始碼執行：

```sh
git clone https://github.com/anan1999/skillctl.git
cd skillctl
python -X utf8 demo.py --open
```

已有 checkout 就從該目錄執行最後一行。報告以英文顯示。按 **See the blocked update** 查看更新為什麼被擋，再按 **See the merge** 查看合併結果。也可從上方直接選擇任一步驟。

1. **本機修改**：你加了一條「交接時註明審閱者」的規則。
2. **更新被擋**：上游也有更新，畫面顯示哪個檔案不同、為什麼不能直接覆蓋。
3. **合併結果**：本機規則保留下來，上游新內容也加入了。

![實際 demo 的合併結果](demo-preview.png)

這會在兩個暫存目錄實際驗證安裝、阻擋與合併，完成後清除暫存 skills。
不會碰你已安裝的 skills、不會操作板子或呼叫模型。
預設報告 `skillctl-demo.html` 留在執行指令的目錄，可離線重新開啟。
若瀏覽器沒自動開啟，打開終端機印出的 HTML 路徑即可。

再次執行請換一個輸出名稱。以下為原始碼版本；使用 `uvx` 時，將同樣的 `--output demo-again.html` 加在 `demo` 後面。

```sh
python -X utf8 demo.py --output demo-again.html --open
```

想實際操作技能清單，可以用暫存技能開啟管理頁：

```sh
uvx --from git+https://github.com/anan1999/skillctl.git skillctl dashboard --demo --open
```

點選 `merge-demo`，按「預覽合併更新」查看差異。關閉時在終端機按 Ctrl+C。[管理頁操作說明](dashboard.zh-TW.md)

## 設定要管理哪裡

若已用 `uv tool install git+https://github.com/anan1999/skillctl.git` 安裝，請執行 `skillctl init`。以下使用原始碼版本，在 skillctl 的 checkout 執行：

```sh
python -X utf8 skill_manage.py init
```

引導會依序詢問：

| 問題 | 怎麼選 |
| --- | --- |
| Source / 來源 | 上游 skills 的本機資料夾；剛開始試用可按 Enter，用內附範例。 |
| Project / 專案 | 填你要管理的專案路徑；預設是目前目錄，不一定是你的工作專案。 |
| 管理位置 | 列表會把已存在的目錄排前面。選編號；多個用逗號分隔；0 可填自訂目錄。 |
| State / 收據 | 原本用過 skillctl，請沿用原收據目錄，才能保留納管與還原歷史。 |
| Save / 儲存 | 看完來源、目標、收據位置後，輸入 y 才儲存。直接 Enter 就取消。 |

初始化只建立 `~/.config/skillctl/manager.json`。
不會自動安裝、接管或更新 skills，已經有設定就顯示並保留原樣。
目錄存在只代表找得到檔案，不代表 agent 已載入。

完成後，複製引導印出的查詢命令。只有一個管理位置時也可執行：

```sh
python -X utf8 skill_manage.py locations
python -X utf8 skill_manage.py list
```

有多個位置時，使用引導給你的 `list --target "名稱"` 命令。
`missing` 是來源有、目標尚未安裝；`unmanaged-*` 是目標已有、尚未接管。
先確認位置正確，再決定要管理哪些 skills。

需要自訂設定檔或由 agent 代跑？看 [初始化選項](initialization.md)。

## 讓 AI 用中文幫你管理

如果初始化時用了內附來源，先預覽 manager skill 的安裝：

```sh
python -X utf8 skill_manage.py preview install skillctl-manager
```

看清楚安裝目標與差異，把回傳的 `plan_id` 放入下一行，才會真正安裝：

```sh
python -X utf8 skill_manage.py apply YOUR_PLAN_ID
```

若有多個位置，兩行都加同一個 `--target "名稱"`。
若選了自己的 skills 來源，依 [manager 安裝說明](../skills/skillctl-manager/references/setup.md)
使用 checkout 的 manager 套件，並沿用目前目標與收據。

在新聊天中可直接說：

> 請讀取已安裝的 skillctl-manager 的 SKILL.md，看看有哪些 skills、哪些有更新，
> 哪些更新會影響我的修改。先不要套用。

之後也可以說：

> 用 skillctl-manager 查最近 7 天與 30 天哪些 skills 常用，品質如何；沒測過的請明講。

檔案安裝成功不等於 agent 已載入。要確認真的使用過，請檢查工具紀錄中成功讀取
`SKILL.md` 的證據。未設定使用報告、尚未測試的品質會明確顯示，不會當成 0 次或通過。

## 下一步按需要選

- [把現有 skills 接管、看差異、保留或合併、還原](reconcile.zh-TW.md)
- [使用次數和品質的意義與限制](usage.zh-TW.md)
- [選用的網頁管理介面](dashboard.zh-TW.md)
- [完整命令與架構](guide.md)
- [這次新手流程的驗證範圍](onboarding-verification.md)

執行 `skillctl feedback` 或在管理頁底部點選「試用回饋 / Feedback」，可先檢視環境摘要，再自行決定是否複製到[公開表單](feedback.md)。請勿分享私人路徑、技能內容、對話與金鑰。
