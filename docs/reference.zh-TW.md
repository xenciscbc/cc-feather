# cc-feather 參考

[English](reference.md) | **繁體中文**

[README](../README.zh-TW.md) 提供概覽與設計取捨；這份文件說明每條分派規則的用途與適用時機，並連到寫明該規則的流程或審查狀態項目。每條規則只寫一次，寫在負責它的檔案裡，主 Agent 依循的是那些檔案，不是這份文件（[ADR 0017](adr/0017-each-delegation-rule-is-written-once.md)）。這份文件也說明這個流程的限制，以及仍由你承擔的風險。名詞定義見 [CONTEXT.md](../CONTEXT.md)。

## 自動審查

審查步驟、負責角色與各步驟的通過條件見 README 的[分派與預設模型](../README.zh-TW.md#分派與預設模型)。

規則寫在哪裡：分派對象、派工、安全關鍵變更的定義，以及接收或補救子 Agent 的結果，寫在[分派 skill](../skills/delegation/SKILL.md)；各審查步驟共用的狀態，例如次數、停止門檻、有效範圍、完成標準、commit、最終檢查、你的決定、恢復的 session 與派工紀錄，寫在[審查狀態規則](../skills/delegation/references/review-state.md)；各步驟自己的規則寫在[計畫審查](../skills/delegation/references/plan-review.md)、[程式碼審查](../skills/delegation/references/code-review.md)、[結果驗證](../skills/delegation/references/outcome-verification.md)與[對抗式審查](../skills/delegation/references/adversarial-review.md)程序，預覽的規則寫在[預覽流程](../skills/delegation/references/preview.md)。下文的「審查狀態規則的 Reading set」指審查狀態規則中以該名稱粗體開頭的項目。主 Agent 在任何依賴審查狀態規則的決定或 brief 之前，會完整讀過審查狀態規則，如其中的 Reading it 所說。

- **沒有計畫的工作**不自動審查：這個流程是為了依你同意的計畫施工的工作。出錯後難以挽回的工作，也就是安全關鍵變更、資料遷移或不可逆操作，須先寫出計畫、通過審查並經你同意才施工，所以風險最高的工作不會在沒有計畫時開始。規則寫在[計畫審查程序](../skills/delegation/references/plan-review.md)。
- **依 claim 審查的時機：**在 auto 下，每個 claim 一實作完成並 commit 就接著審查與驗證，不等整份計畫實作完，所以早期 claim 的問題會在後面的 claim 建立在它之上之前被發現。這是 auto 唯一的審查時機，而同一個工作樹裡的審查仍與實作輪流進行，如「審查依序進行」所說。規則是審查狀態規則的 Per-claim timing。
- **相依的 claim：**在 auto 下，依 `Blocked by` 行或計畫本身的順序依賴另一個 claim 的 claim，要等那個 claim 通過才開始，所以它不會建立在審查還可能改變的工作上；沒有這種相依的 claim 不必等待。它所依賴的 claim 停下或沒有你的決定就無法通過時，它也跟著停下，由你決定，你也可以讓指定的相依 claim 繼續。規則是審查狀態規則的 Dependent claims。
- **固定的通過：**在 auto 下，已通過的 claim 不會因另一個 claim 的改動而重新打開，只要那項改動經過那個 claim 自己通過的審查，所以後面的 claim 碰到前面的檔案時，不會讓計畫重跑一輪審查；這項改動造成的問題，由做出改動的 claim 修正。沒有經過通過的審查的改動仍會重新打開；在 `off` 下，改動 claim 的檔案一律會重新打開它；claim 只有在自己的閱讀範圍寫明時，才能改動另一個 claim 的驗收檢查。規則是審查狀態規則的 What a pass covers。固定的通過有其限制：後面 claim 的 reviewer 只讀它自己的閱讀範圍，可能不知道前面 claim 的設計用意；前面 claim 的某項性質，若沒有任何最終檢查執行的驗收檢查涵蓋，就可能被破壞而最終檢查沒有發現。
- **次數上限：**每個步驟連續沒通過的自動呼叫達到[停止門檻](#停止門檻)（預設 2）時就停下，所以一直失敗的流程會等你，而不會無止境地重試；停下絕不等於通過。計畫審查以計畫計，其他步驟以 claim 計，每次嘗試的呼叫都算一次，同一 session 內改名、換 reviewer 或換模型都不會讓次數歸零；恢復的 session 重新計數，以 resume 或 continue 延續的對話則保留原有次數。規則是審查狀態規則的 Transitions、What counts as a call 與 What does not reset a count，各程序計數的步驟也說明它自己的 INCONCLUSIVE 怎麼算。
- **施工中的重審：**你同意的內容改變時，也就是重大偏離，或發現計畫缺少的安全控制或不變條件時，才會重審計畫，所以實作不會跑在同意的計畫前面；受影響的後續工作會等修訂後的計畫通過審查並經你同意。措辭調整或在已同意的結果、範圍與驗收條件內的修改，不會重審計畫；相關程式碼仍隨所屬 claim 經過程式碼審查與驗證。規則是[計畫審查程序](../skills/delegation/references/plan-review.md)的第 5 步，以及審查狀態規則的 Deviations 與 Deviation scope。
- **問題分級：**審查只會因為 claim 還沒完成而擋下它：驗收條件照所寫的內容沒有達成、既有行為被破壞、引入安全問題或資料遺失，或偏離計畫。這讓審查不會用 claim 範圍以外的問題擴大工作，而安全問題與資料遺失不論驗收條件怎麼寫都會擋下。不是這兩者的既有行為破壞，要有失敗的測試或重現步驟，其他問題都記下來留待之後。兩種模式、每位使用者都用同樣的標準，沒有可以調整它的設定。標準是審查狀態規則的 Completion criteria；各步驟如何處置問題寫在它的程序裡。
- **後續紀錄：**一份工作的非阻擋問題保存在一份紀錄裡，所以工作完成時不會遺失，也能成為你選擇開始的之後計畫的依據。它只是資料：下一步永遠是由你決定要不要開始之後的計畫，其中引用的問題都標為不可信，讀取或接續它都不代表任何授權，接受並合併也從不依據它。之後的計畫不會自動開始；修正已記錄問題的新計畫，照一般規則算是新的工作。主 Agent 依任何問題提出或採用一項要求或修正之前，會先權衡這個情況何時會發生、最壞而可信的後果，以及既有規則是否已經涵蓋，所以少見的邊緣情況不會增加規則；這項權衡從不改變什麼會擋下。紀錄是審查狀態規則的 Follow-up record，權衡寫在[分派 skill](../skills/delegation/SKILL.md)。
- **未通過：**把關讓還沒通過的工作不進入預設 branch、不 release、不回報完成：沒拿到 APPROVED 的 claim 視為未審查，沒有有效 CONFIRMED 的視為未驗證，安全關鍵 claim 還要有有效的 HELD。claim 受把關期間，進行中的交接會記下它還缺什麼，所以單一通過（例如 `off` 下明確要求的審查）絕不會讓 claim 進入預設 branch。唯一例外是你決定接受並合併（見你的決定）。規則是審查狀態規則的 Commit and completion 與 Pending acceptance；REFUTED 或 BROKEN 之後怎麼做，寫在[結果驗證](../skills/delegation/references/outcome-verification.md)與[對抗式審查](../skills/delegation/references/adversarial-review.md)程序。
- **有效範圍：**通過只對它審過的內容有效，所以之後的改動無法沿用先前的通過：改動 claim 的檔案或其相依項目，會重新打開它的程式碼審查與驗證；改動環境會重新打開驗證；安全關鍵 claim 的測試目標，或與它共用安全假設的內容有改動時，會重新打開 HELD。重新打開的步驟接續它的次數，不會從零開始。規則是審查狀態規則的 What a pass covers 與 Reopened calls；共用安全假設的變更組合後版本的審查，是[對抗式審查程序](../skills/delegation/references/adversarial-review.md)的第 9 步。
- **Commit 條件：**在 auto 下，主 Agent 可以不經詢問，在 claim 通過前先 commit，推到它為這項工作建立的 branch，並開 PR 列出尚未驗收的 claim，所以每次審查都針對一個具名的 commit，進行中的工作也不會遺失。進入預設 branch、release、回報完成與把 ticket 設成完成，仍要等審查通過或你決定接受並合併。要推到不是它建立的 branch 前會先問你，開 PR 不等於可以 merge，你明確說不要 commit 或不要 push 時，以你的指示為準。每個 commit 只包含 claim 的檔案，由主 Agent 以名稱加入並 commit，所以你先前 stage 的內容不會進入其中。規則是審查狀態規則的 Commits before the passes、Repository authority 與 Commit and completion。
- **事後檢查：**只有在授權操作之後才會存在的驗收項目（例如 commit 之後的 tag），無法在操作前驗證，所以由主 Agent 在操作後檢查並回報；其餘部分在操作前驗證。規則是審查狀態規則的 Postconditions。
- **審查依序進行：**審查判斷的工作樹在它執行期間不會被其他東西改動，所以它的結論針對的就是它指名的 commit；因此在同一個工作樹裡，審查與實作輪流進行，呼叫期間 claim 依賴的檔案有變動時，該次呼叫的通過不予採用。主 Agent 不會自行為審查建立 worktree，因為建立 worktree 可能要重新安裝相依套件或重新建置專案。你分開在不同 worktree 進行的工作可以平行。規則是審查狀態規則的 Serial within a working tree。
- **最終檢查：**進入預設 branch 或 release 之前，主 Agent 會在要進入預設 branch 的 commit 上執行計畫的整體驗收檢查（例如完整測試），這是它自己的執行，遵守[審查狀態規則](../skills/delegation/references/review-state.md)中的 Execution 規則。這樣各自通過的 claim 也會一起檢查，在 auto 下還會在那裡重跑每個 claim 的主要驗收。它不是審查步驟，也不產生結論；在 auto 下，記錄在計畫派工紀錄中的通過，可依下方派工紀錄一項所說的條件，跨 session 與 context 壓縮沿用，在 `off` 下則每個 session 都重新執行。失敗由歸因的 claim 修正，或由主 Agent 加入的修正用 claim 修正，進入預設 branch 要等它通過或你決定接受並合併。不允許執行儲存庫程式碼時，這項檢查會記為未執行，主 Agent 會在進入預設 branch 之前，以及任何接受並合併的決定中告訴你。Status-only commit 是計畫的工作進入預設 branch 之後、只改狀態的 commit，它不需最終檢查就能進入預設 branch，auto 與 `off` 下都一樣：每次 push 時，主 Agent 從 Git 確認它以及這次 push 加入遠端預設 branch 的每個其他 commit（都不是 merge）只改了計畫各 ticket 的 `Status:` 行、ticket 狀態規則寫在 `## Comments` 標題下的註記，以及你的 tracker 慣例有定義時 spec 的狀態行，並把最終檢查回報為「not needed (status-only)」，附上 anchor 與範圍。「不需要」既不是通過，也不是未執行：它不需要你決定接受並合併，也不會把任何通過、HELD 或 release 回答帶到那個 commit；範圍內任何 commit 的失敗仍會擋下合併，主 Agent 只在說明 commit、anchor、範圍與每個 commit 改動的路徑之後，依你自己的話才 push，release 或 tag 那個 commit 時仍依 release 的規則。計畫外的 release 是計畫的工作進入預設 branch 之後，在改動超出 status-only commit 可改範圍的 commit 上 release 或打 tag，計畫的最終檢查與審查判斷過的 commit 除外，合併時產生的 commit 也算在內：那個 commit 沒有有效的最終檢查通過時，主 Agent 不會直接開始最終檢查，而是先問你要執行它（auto 下在 release 問題中選 `full` 或 `related`），還是不跑它就接受並合併這次 release，並等你回答，auto 與 `off` 下都一樣，在你回答之前什麼都不 release 也不打 tag。這個提問會寫出那個 commit 的完整 SHA、範圍與每個 commit 改動的路徑、那個 commit 實際的最終檢查狀態，以及每個不會執行的 Landing-required 套件，並列出範圍改動到的每個 claim 與它缺少的關卡；只有你明確選擇不跑最終檢查就 release 那個 commit 的回答才算數，所以「繼續」、「打 tag」或沒有回應都不算，其他任何回答都會先執行最終檢查。這個選擇是接受並合併的決定，只涵蓋它在那個 commit 上寫出的狀態，之後在那裡出現的失敗仍會擋下 release，它不是要求打 tag 的指示，每個 Release-required 套件仍會執行，除非你對套件部分的回答把它排除；在 auto 下主 Agent 會把這個選擇與 release 問題一起記錄，在 `off` 下主 Agent 什麼都不記錄，這個選擇只在這個 session 中、context 壓縮之前有效，即使交接紀錄註記了它也一樣。修正用的 claim 依它改動的內容判定是否屬於安全關鍵，主 Agent 仍不先問你就加入：屬於安全關鍵的修正用 claim 沒有計畫審查、安全分析或對抗式審查，主 Agent 會在最後揭露它，附上問題、修正摘要以及它沒有經過對抗式審查，由你決定是否帶著它合併。規則是審查狀態規則的 Final check。檢查不會在最後的 commit 上重做所有事：claim 主要驗收以外的驗收項目不會重跑，無法重跑的驗收檢查（例如手動檢查）也不會重做。檢查所執行的儲存庫程式碼掌控自己的輸出，所以它可以讓該失敗的檢查通過、隱藏檢查少跑了測試，或讓失敗指向錯誤的 claim；最後這種只會讓修正找錯對象，修正之後檢查會再執行一次。在 auto 下，最終檢查依計畫的最終檢查範圍執行：`full` 執行計畫的整體驗收並重跑每個 claim 的主要驗收，`related` 只重跑每個 claim 的主要驗收，所以各 claim 的相關測試已涵蓋計畫所改內容時，計畫可以不跑完整測試就進入預設 branch。在 `full` 下，claim 主要驗收的某個指令，若整體驗收在同一個 commit 上自己的執行明確跑過它，就不再跑第二次：同一個工具，決定跑哪些測試與如何跑的條件也相同，例如選項、設定、環境變數、工作目錄、import 或 module 形式，以及該 claim 的執行條件，差別只在這個指令指定的是整體執行所選範圍的一部分，且執行的輸出顯示這個指令指定的每個測試單位都有執行並通過；主 Agent 無法確立這一點的指令會另外執行，而在 `related` 下每個 claim 的主要驗收都自己執行。計畫的派工紀錄會為每個被涵蓋的 claim 寫出整體執行取代的指令與整體指令，計畫結束時的決定與完成報告會列出被涵蓋的 claim。是否涵蓋是依指令與執行的輸出判斷，而輸出由儲存庫程式碼掌控，只在與整體執行的其他部分一起跑時才通過的測試也偵測不到。計畫審查會建議一個範圍並說明理由，主 Agent 在 READY 之後、與資源風險提議同一次的提問中問你，附上計畫審查的建議與它自己的建議；即使沒有未決定的提議也會問，但計畫除了各 claim 的驗收之外沒有整體驗收時不會問，因為兩種範圍會跑相同的檢查。只有你自己對主 Agent 所問範圍問題的回答能設定範圍，沒有這個提問時你表示的選擇不會設定範圍；你要求改變範圍時，主 Agent 會問你一個新的範圍問題。提問之前，主 Agent 會在計畫的派工紀錄中把問題標為待回答，並附上提問時依據的建議，你的回答在主 Agent 記錄下來時取代這個標記；在那之前、回答不清楚，或沒有詢問範圍時，範圍是 `full`，所以因 context 壓縮而遺失的回答只會擴大最終檢查。release 或 tag 時，要打 tag 的 commit 上若已有有效的 `full` 通過（主 Agent 自己的或記錄下來的），就直接沿用，但只省略範圍的提問，主 Agent 仍會詢問每個在那裡還沒有通過的 Release-required 套件；沒有有效的 `full` 通過時，主 Agent 還會針對那個 commit 問你要執行 `full`，還是以那個 commit 上 `related` 的執行打 tag，並說明 `related` 不跑整體驗收，只重跑這份計畫各 claim 的主要驗收。主 Agent 會在計畫的派工紀錄中，把這個 release 問題標為待回答，作為寫明那個 commit 的獨立項目；在你的回答記錄下來之前或回答不清楚時，release 執行 `full`；你的回答只適用於那個 commit，不會改變計畫的範圍，也不是要求 release 或打 tag 的指示，release 或打 tag 仍需要你的指示。以 `related` release 需要那個 commit 上通過的 `related` 執行，且只省略那裡的整體驗收：在那個 commit 上觀察到的失敗（包括整體驗收的失敗），以及其他需要你決定接受並合併的事項，仍然需要這個決定，tag 的報告也會寫出這次 release 用的是 `related`。依所選範圍執行的結果與其他最終檢查一樣算通過或失敗，沒有依所選範圍執行的最終檢查需要你決定接受並合併，計畫結束時的決定與完成報告會寫出最終檢查執行時的範圍。選擇範圍不是審查事件；之後的計畫審查在建議與上次提問所依據的建議不同，或主 Agent 無法確定是否不同時，會再問一次；偏離後的計畫審查維持原建議時，那次審查需要你給的同意會寫出計畫維持的範圍與計畫審查的理由。在 `off` 下沒有範圍，最終檢查照舊執行計畫的整體驗收。範圍的規則是審查狀態規則的 Final check scope。
- **不重跑已通過的步驟：**一個結果只判斷一個 commit，所以後來的改動即使不可能影響它，主 Agent 仍會重跑。每項改動都只改到文件或註解中的文字，而且沒有任何工具、測試或模型會依它行事時，在 auto 和 `off` 下主 Agent 都可以先問你，每個步驟各列一項，寫明它判斷的 commit、之後每個改動的路徑、為什麼不影響這個步驟，以及主 Agent 無法排除的事項。只有你的回答明確選擇不重跑那個步驟才算數；「合併吧」、「繼續」或沒有回答，主 Agent 都會重跑。這時 APPROVED 或 CONFIRMED 仍是對它判斷過的 commit 的判斷，相依的 claim 可以繼續；最終檢查或 HELD 在新的 commit 上記為未執行，絕不記為通過，由你在計畫結束時的決定中接受。你的決定不會免除任何失敗，也不是要求合併、推送或打 tag 的指示。文件會被測試或模型讀取的專案很少用得到它；先 commit 文件、再跑最終檢查，可以避免大部分的重跑。失敗的檢查若證據指向環境，例如另一個程序占住磁碟時逾時，主 Agent 不會去修正，而是回報並等你選擇：再跑一次、當成缺陷處理，或接受它；不論選哪一個，那個 commit 都維持失敗。規則是 [no-repeat 規則](../skills/delegation/references/no-repeat.md)與審查狀態規則的 Final check。
- **你的決定：**步驟等你決定時，主 Agent 會把你的決定記為重審、延後、取消、修改驗收、豁免或接受並合併其中一種，並註明範圍，所以一個決定只涵蓋它寫明的內容。豁免會連同剩餘風險持續列出，絕不算通過。接受並合併是你明確接受某個 claim，即使它缺少一關或兩關，或缺少 HELD，並記下所接受的 commit、缺少的關卡與剩餘風險；之後若有相關變更就失效。你說工作已完成，要等主 Agent 向你確認並記為接受並合併，才算驗收；說「繼續」或關掉 auto，都不代表接受已知的缺陷。規則是審查狀態規則的 User decisions。
- **最後一次決定接受並合併：**主 Agent 只問你一次接受並合併的決定：在計畫的每個 claim 都完成審查、最終檢查已執行或記為未執行之後，進入預設 branch 或 release 之前，所以你是看著整份計畫決定，而不是一個 claim 一個 claim 決定。在 auto 下，即使沒有 claim 需要你決定也會問，清單寫明最終檢查的狀態、每個 claim 的通過、缺少的關卡與未解決的阻擋性問題、每個安全關鍵 claim 的對抗式審查結果、每個安全關鍵的修正用 claim、後續紀錄，以及這個流程不檢查的事項。你可以以整個 claim 為單位只確認清單的一部分；說「繼續」、沒有回應或關掉自動審查都不算確認，這個決定也只涵蓋清單上列出的內容。規則是審查狀態規則的 Accept and land at the end of the plan。這個流程不檢查的事項是：後面 claim 的審查者只讀自己的閱讀範圍，可能不知道前面 claim 的設計意圖；沒有任何重新執行的驗收檢查涵蓋的前面 claim 特性，可能被破壞而最終檢查不會發現，主要驗收以外的驗收項目也不會在最後的 commit 上重新執行；無法重新執行的驗收檢查（例如人工檢查）不會在最後的 commit 上重做；對抗式審查攻擊的 commit 並沒有被 claim 自己的程式碼審查與驗證整體審過；對抗式審查的發現不在這份計畫中修正；安全關鍵的修正用 claim 不經過對抗式審查；以及主 Agent 照派工紀錄所寫的內容採信，所以修改它就會改變主 Agent 相信的內容。你在這個決定中選擇的重審可以補回其中一部分。
- **授權：**通過不代表新的授權；READY 且原本已有授權的工作直接繼續，不固定再問一次。規則是[計畫審查程序](../skills/delegation/references/plan-review.md)的第 5 步與審查狀態規則的 Repository authority。
- **明確要求**計畫審查、程式碼審查、驗證或對抗式審查（包括 `/cc-feather:adversarial-review`）時不受開關限制，所以你隨時都能要求審查；它只執行你要求的那一項，不計入次數，也不會讓任何步驟的次數歸零。在 auto 下，若它讓自動流程已停下的步驟通過，自動流程會從那裡接續。規則是審查狀態規則的 What an explicit call runs 與 Clearing a stop。
- **停下之後：**已停下的步驟明確通過時，停止狀態解除，但次數不變，所以同一份工作在該步驟之後的自動呼叫（例如修正後的審查），在次數大於或等於停止門檻時仍需要你要求；停下就是為了讓你參與。規則是審查狀態規則的 Clearing a stop 與 Next automatic call。
- **要求審查時：**在 auto 下，你要求的審查算自動或明確，取決於流程是否正該跑那個步驟，主 Agent 派出前會先說明是哪一種，因為這決定它怎麼計數。規則是審查狀態規則的 Classifying a request。
- **實作完才做計畫審查：**在 auto 下，工作已經實作，但這個 session 沒有它的計畫審查紀錄，例如在另一個 session、Claude 以外或 review 為 off 時實作的，主 Agent 會在任何審查前先問你：要先補計畫審查，還是直接做程式碼審查，所以略過計畫審查是你的選擇。直接做程式碼審查會把缺少的 READY 記為豁免，但不會豁免安全分析。規則是審查狀態規則的 Implemented before plan review。
- **重試：**每次嘗試的呼叫都算一次，包括暫時失敗後的一般重試，所以重試無法繞過停止門檻；派出前就發現角色或新 context 不可用，不算一次呼叫。規則是審查狀態規則的 What counts as a call 與[分派 skill](../skills/delegation/SKILL.md) 的 Accept or recover。
- **狀態不明：**這個 session 中無法確定次數、結論或阻擋事項時（例如 context 壓縮後；壓縮不算新的 session），主 Agent 會視為已停下並問你，而不是用猜的。每次審查結果都會附上目前的次數。規則是審查狀態規則的 Unknown state。
- **派工紀錄：**在 auto 下，計畫的審查狀態透過每份計畫一份、放在 `.feather/dispatch/<name>.md` 的紀錄帶到新的 session，所以新的 session 或 context 壓縮後的主 Agent，不會重新審查已通過的工作，也不會再問它記有 READY 的已實作工作。它不保存次數、攻擊細節或機密，主 Agent 也讓它不進 Git。次數仍在每個新的或恢復的 session 重新計算，以 resume 或 continue 延續的對話則保留原有次數。它也記錄每次最終檢查的執行，包括 commit、範圍、每個 claim 閱讀範圍的雜湊、結果與時間；主 Agent 只在 `HEAD` 仍是那個 commit、工作區的讀取沒有變動、每個 claim 的閱讀範圍都沒有改變，且那次執行的範圍涵蓋現在需要的範圍時，才沿用記錄下來的通過，release 或 tag 需要 `full` 的通過，除非你為那個 commit 選了 `related`；記錄下來的失敗讓那個 commit 維持失敗，其他情況主 Agent 會在進入預設 branch 前重新執行最終檢查。主 Agent 沿用記錄下來的通過時，計畫結束時的決定與完成報告會說明這一點，並附上那次執行的時間。沿用的通過偵測不到執行之後的環境變動（例如工具升級），紀錄也照所寫的內容採信。在 `off` 下，主 Agent 不寫派工紀錄，每個 session 都會重新執行最終檢查。規則是審查狀態規則的 Dispatch record。主 Agent 照紀錄所寫的內容採信，所以有人或審查、最終檢查執行的儲存庫程式碼修改它，就會改變主 Agent 相信哪些通過與結果；cc-feather 不防範這一點。
- **成本：**在一個 session 內一次不中斷的完成過程中，停止門檻為 K 時，一份有 N 個 claim、其中 S 個是安全關鍵 claim 的計畫，至少自動呼叫 1 + 2N + S 次，最多約 K³ + K(K+1)N + KS 次，因為每個 claim 最多 K(K+1) 次（最多 K 次驗證，其間最多 K − 1 次修正各最多 K 次程式碼審查，再加上第一次驗證前最多 K 次程式碼審查），安全關鍵 claim 最多 K(K+1) + K 次（再加上最後一次執行的最多 K 次對抗式審查，那裡的 BROKEN 只記錄、不修正），計畫審查與最終檢查的修正合計最多 K³ 次（最多 K 次計畫審查，加上最終檢查停下前連續最多 K − 1 次修正，每次修正在造成失敗的 claim 或修正用的 claim 中最多 K(K+1) 次程式碼審查與驗證）。預設 K = 2 時，一次不中斷的完成過程中每個 claim 最多 6 次、安全關鍵 claim 最多 8 次，整份計畫約 8 + 6N + 2S 次；K = 10 時則是 110 次、120 次與約 1000 + 110N + 10S 次。因為每次修正都要重新審查與驗證，上限增加得比 K 快。有安全關鍵 claim 的計畫，還會對每份計畫或共用的信任邊界做一次安全分析；重新打開的 claim、最終檢查的修正與每次經你同意的重大偏離都會再增加呼叫；預設角色都是 opus/high。你在最後的決定中選擇重審時，選擇的審查會再增加呼叫，若重審改動了程式碼，最終檢查也會再執行。要降低成本，維持較低的停止門檻，或用 `/cc-feather:model` 調整角色，例如 `verifier.effort=medium`；package 預設不變。計畫要切成多細的 claim，由寫計畫的地方決定（例如 spec、規劃或切票的 skill），不是 cc-feather。預覽如何列出這些上限，寫在[預覽流程](../skills/delegation/references/preview.md)。
- **獨立性：**每次審查都在新的 context 中自行取得證據，但通常和主 Agent 用同一個模型。想要模型多樣性，可用 `/cc-feather:model` 把 analyst 或 reviewer 設成其他模型。cc-feather 看不到也無法保證主 Agent 的模型；換角色模型不會讓該步驟的次數歸零。若你有其他廠商的模型，可另外明確要求第二意見，它不屬於這個流程。

**哪份文件是計畫。**計畫就是你要求主 Agent 實作時指名的那份文件；指名即代表你同意它，指名什麼也決定了它有哪些 claim。這些規則是給主 Agent 的指示，沒有任何工具強制執行；測試只確保各文件說法一致。它們寫在[計畫審查程序](../skills/delegation/references/plan-review.md)的計畫辨識與 spec 檢查清單，以及審查狀態規則的 Reading set、Ticket status、Claim changes、Deviation scope、Spec updates 與 Conversation plans。

- **一份 spec：**你指名的 spec 就是計畫，除非它自己列了 claim，否則就是一個 claim。它還有未完成的 ticket 時，主 Agent 會先問你要實作 spec 本身還是它的 ticket，因為答案決定審查什麼、有幾個 claim。
- **一份 spec 的 ticket（全部或部分）：**你指名的 ticket 是一份計畫，只做一次計畫審查，所以該放在一起的 ticket 會一起判斷；每張未完成的 ticket 是一個 claim，它的 `Blocked by` 行就是相依關係。
- **單一 ticket：**單獨指名的 ticket 就是計畫，也是它唯一的 claim，計畫審查仍會拿它對照它的 spec。
- **不屬於任何 spec 的 ticket**（沒有 `Spec:` 行、parent 參照或同一個目錄把它連到某份 spec，你也沒有把它指名為某份 spec 的 ticket）自成一份計畫，不做檢查清單：指名它就代表你同意它。你指名為某份 spec 的 ticket，就是那份 spec 的 ticket，如「辨識 ticket」所述。**沒有 ticket 的 spec** 沿用它列出的 claim，或整份是一個 claim，前提是它有自己的範圍與驗收條件。
- **例子：**`docs/specs/login.md` 有尚未完成的 ticket 01、02、03，且 03 `Blocked by` 02。「實作 login spec」時主 Agent 會先問你：答「ticket」是一份有三個 claim 的計畫，計畫審查一次，03 等 02 完成；答「spec」則整份 spec 是一個 claim。「實作 ticket 02 和 03」是一份有兩個 claim 的計畫。在新 session 中「實作 ticket 02」，則 ticket 02 是計畫，也是它唯一的 claim，它的審查讀 ticket 02 與它引用的 `login.md` 部分。沒有 ticket、也沒有列 claim 的 `docs/specs/logout.md`，指名它就是一個 claim。
- **spec 作為檢查清單：**計畫是某份 spec 的 ticket 時，計畫審查把 spec 當作檢查清單，而不是計畫的一部分，讓 ticket 留在 spec 的範圍內，引用適用於它的決定、安全不變條件與 Out of Scope 條目，並在全部指名或完成時涵蓋 spec 的結果。缺少涵蓋或引用都是阻擋事項。
- **引用：**引用指向 spec 中的一個部分，例如段落、編號項目或 `S2` 這類識別碼，所以 ticket 的審查只讀適用於它的內容，而不是整份 spec；`Spec:` 行不算引用，引用無法對應到恰好一個部分時，在計畫審查就是阻擋事項。
- **審查讀什麼：**claim 的實作者與它的程式碼審查、結果驗證與對抗式審查讀同一組閱讀範圍，也就是 claim 所寫的文字與它引用的 spec 部分，所以每個步驟都依同一份文字判斷這個 claim，這份文字改變時也會被發現。安全關鍵 claim 的 brief 帶的是它自己的安全不變條件與測試目標，不是其他 claim 的。ticket 在這個 session 沒有它的計畫的 READY 就被實作或審查時，它的閱讀範圍是整份 spec。這些是給模型的指示：角色仍可能打開整份 spec 檔案，只有它的 brief 讓它停在被引用的部分。
- **檢查清單的限制：**檢查清單在計畫審查時執行，看的是當時寫下的 spec 與 ticket；涵蓋檢查只在指名與已完成的 ticket 就是 spec 的全部 ticket 時執行；spec 不是 claim 的驗收條件，所以計畫審查之後，ticket 的各項審查只讀該 ticket 與它引用的 spec 部分，但在這個 session 沒有它的計畫的 READY 就被實作或審查的 ticket 會讀整份 spec，如「審查讀什麼」所述；這些規則是給模型的指示，沒有任何工具強制執行。
- **已涵蓋：**這個 session 已有計畫涵蓋你指名的工作時，就沿用該計畫，保留它的次數、結論與阻擋事項，所以指名單一 ticket 既不會重複審查，也無法繞過已停下的審查。
- **部分重疊：**新計畫與這個 session 既有的計畫重疊時，重疊的工作承接既有計畫尚未解決的結論與阻擋事項，以及它停下時的次數與停止狀態，所以重疊的工作無法繞過停止。規則是審查狀態規則的 Overlap。
- **恢復的 session：**哪些內容帶到新的 session，決定了那裡要重新審查什麼。次數絕不會帶到新的或恢復的 session，以 resume 或 continue 延續的對話則保留原有次數，已完成的 ticket 也不會重做。在 auto 下，通過、對抗式審查結果、未解決的結論與你的決定透過派工紀錄帶過去；在 `off` 下，通過的結論不會帶過去，只有進行中的交接會帶過未解決的結論，所以之前 session 通過的 claim 在進入預設 branch 前要重新審查，除非它的 ticket 顯示它已驗收。規則是審查狀態規則的 Resumed sessions。
- **沒有剩餘工作：**指名範圍內的 ticket 都已完成時，主 Agent 會回報沒有剩下要實作的部分。
- **Ticket 狀態：**claim 通過（兩關，安全關鍵 claim 還要加上 HELD）並 commit 之後，或你決定接受並合併之後，主 Agent 會把它的 ticket 設成你的 tracker 慣例定義、表示已完成的值，所以已完成的 ticket 不會重做；在 auto 下，要等你對計畫做出最後決定之後。專案用 Git 追蹤 ticket 或 spec 時，進入預設 branch 之後設定這些完成值的 commit 若是 status-only commit，就不需最終檢查即可進入預設 branch，如上方最終檢查一項所述，但仍只依你自己的話才 push。完成只代表不再重做：表示不會做的值（例如 `wontfix`）絕不算驗收。規則是審查狀態規則的 Ticket status。
- **辨識 ticket：**主 Agent 依明確連結（例如 `Spec:` 行或 parent 參照）、同一個功能目錄，或你直接指名，來辨識 spec 的 ticket，並先看專案指示有沒有寫 ticket 放在哪裡。全 repo 搜尋可能跳過版本控制忽略的檔案和隱藏目錄，所以搜不到不代表沒有。你指名的內容對不上任何計畫或對上多份時會詢問，並說明實際採用了哪些 ticket。
- **告訴主 Agent ticket 放在哪裡：**在專案的 CLAUDE.md 或 AGENTS.md（或它們指向的檔案）寫一行，說明 spec 和 ticket 放在哪裡，例如「Tickets: `.scratch/<feature>/issues/`, linked to specs in `docs/specs/` by a `Spec:` line」。規劃工具的 setup 可能會幫你寫好這行。如果這份指示檔沒有進版本控制，其他 checkout 就沒有這行，主 Agent 只能退回自己搜尋。
- **不一致：**spec 自己列了 claim 又有 ticket 時，列出的 claim 必須與它所有的 ticket（不論是否完成）一致；不一致會列為阻擋事項，由你決定。
- **修改 claim：**主 Agent 不會為了新增、拆分或修改 claim 而修改 spec 或 ticket，除非你授權，所以你同意的計畫仍是你的；它會保留新舊 claim 的對應與尚未解決的阻擋事項。
- **ticket 的偏離：**由 ticket 組成的計畫發生重大偏離後，審查涵蓋變動觸及的 ticket，而不是整份計畫，只有變動觸及 spec 的結果、範圍、決定或不變條件時，才會再做 spec 檢查清單。這些是給模型的指示：哪些 ticket 受變動影響、變動是否觸及 spec，由主 Agent 判斷；除此之外，檢查清單只在計畫審查時執行，看的是當時寫下的文字。
- **更新 spec：**ticket 切好之後，實作以 ticket 為準；你同意的變動改變了 spec 的結果、範圍、決定或不變條件時，主 Agent 會在你授權後更新 spec，讓之後的檢查與其他 session 讀到同意後的版本。你同意的變動若改到某個 claim 讀的 spec 部分，會重新打開那個 claim 的通過。
- **草擬 spec：**主 Agent 替你草擬 spec 時，除非你要求，不會在裡面列出 claim，也不會切分 claim：它的 claim 在你指名要實作這份 spec 或它的 ticket 時才決定，並和你寫的 spec 一樣分類；見[安全關鍵工作](#安全關鍵工作)。
- **還不算計畫：**既沒有 ticket、也沒有自己範圍與驗收條件的 spec（例如沒有驗收段落的 spec 範本）還不算計畫；主 Agent 會先補齊，並請你確認補齊後的版本。
- **plan mode 與對話中的計畫：**它們的 claim 只存在於該計畫的文字中，其他 session 看不到；這是已接受的限制。新的 session 只會依它的原文、現有紀錄或你確認過的版本來使用這類計畫。
- **檔案位置：**spec 放在哪裡、ticket 是否 commit，不由 cc-feather 決定；它使用實作的 session 手上有的檔案。

### 審查等級

在 auto 下，每份依計畫施工的計畫都有一個審查等級（Review level），由你在它的第一個 claim 實作之前選擇：`standard` 是自動流程；`light`；或 `off`，也就是對這份計畫關閉自動審查。原因已知的小修正一旦寫成 ticket，原本就得等自動流程的每一步，所以 `light` 讓它只經過一次獨立檢查就能完成，而選擇權仍在你手上。主 Agent 會建議一個等級並附上一行理由，提問時把建議放在第一個；你在自己的指示中指定的等級就是你的選擇，寫在 ticket 或 spec 裡的等級只作為建議的參考，所以文件無法自行降低你工作的審查。

`light` 就是對這份計畫用 `off`，再加上三件主 Agent 自行做的事：它請 reviewer 審查每個實作完的 claim 的程式碼，這些呼叫算作自動呼叫，所以一直沒通過的審查會在[停止門檻](#停止門檻)停下，收到 CHANGES_REQUESTED 時先修正發現的問題再請它審查；它執行 claim 驗收的每一項並回報每項實際觀察到的結果，沒執行的項目回報為未執行；之後它在對話中停下，不用提問工具，列出審查結論、驗收結果、未解決的發現與剩下的工作，包括合併。它不用提問工具停下，是因為你略過的待回答問題仍會讓模型再跑一次，而在對話中結束的回合讓你可以用 `/clear` 或新的 session 離開。

主 Agent 只在計畫的每個 claim 都原因已知、範圍小、驗收能直接顯示結果，沒有任何 claim 建立在另一個 claim 的設計上（例如被另一個 claim 阻擋的 claim），也沒有任何 claim 是安全關鍵，而且整份計畫不遷移資料、沒有不可逆操作、沒有可預見的資源風險，也不改共用的測試支援或建置設定時，才建議 `light`，因為這些是失敗代價小的修正。計畫有幾個 claim 不是判斷依據。`light` 放棄計畫審查、結果驗證、作為記錄關卡的最終檢查、派工紀錄，以及進行中的交接所記錄的 claim 以外的把關，與 `off` 完全相同，並保有 `off` 保有的每條規則，包括安全關鍵工作的安全分析與交給 security-executor。主 Agent 絕不自行調高或調低等級：在這個 session 還不知道你的選擇時，等級就是 `standard`，除非進行中的交接記錄了你的選擇，所以遺失回答只會多花審查，絕不會少掉審查；`light` 的計畫若發現需要安全關鍵變更或出現重大偏離，會停下來由你重新選擇它的等級。規則是[審查狀態規則](../skills/delegation/references/review-state.md)的 Review level，由[計畫審查流程](../skills/delegation/references/plan-review.md)提問；見 [ADR 0023](adr/0023-a-plans-review-level-is-the-users-choice.md)。

### 安全關鍵工作

```text
/cc-feather:adversarial-review 檢查 src/auth 的 session token 驗證，使用計畫指定的測試伺服器
/cc-feather:adversarial-review 密碼重設流程 HEAD~3..HEAD
```

安全關鍵 claim（Security-critical claim）是結果包含安全關鍵變更的 claim：改變信任邊界上的安全保證，或改變安全控制的實作或設定，包括敏感資料流向哪裡、不受信任的資料在下游如何被解讀。身分驗證、授權、session 與 CSRF、憑證、密碼學、輸入驗證與存取控制都是例子，不是完整清單；主 Agent 依變更實際做了什麼來判斷，而不是看關鍵字。這類 claim 出錯可能洩漏資料或權限，所以會得到更多關注：它由 security-executor 實作，`off` 時也一樣，主 Agent 也會在開始處理計畫的 claim 之前先分類。定義、分類方式與工作交給誰，寫在[分派 skill](../skills/delegation/SKILL.md) 的 Select and prepare 與[計畫審查程序](../skills/delegation/references/plan-review.md)。

在 `auto` 下，有安全關鍵 claim 的計畫會先做唯讀的安全分析，再對修訂後的計畫做計畫審查，所以審查要檢查的安全不變條件與可拋棄的測試目標，在動手建置前就寫進 claim。安全分析改變計畫時，由你同意修訂後的計畫。安全分析不計入停止門檻，已實作工作即使豁免了缺少的 READY，也不會因此豁免它。規則寫在[計畫審查程序](../skills/delegation/references/plan-review.md)的安全分析與[分派 skill](../skills/delegation/SKILL.md)。

對抗式審查是第三步：adversary 嘗試攻破這個 claim，回覆 HELD、BROKEN 或 INCONCLUSIVE，所以安全關鍵 claim 不只被審查，還會被攻擊。在 `off` 下，要在同一個 commit 拿到有效的 APPROVED 與 CONFIRMED 之後才算數，BROKEN 要在完成前回頭修正；在 auto 下，它只在最終檢查於最後的 commit 通過後，在那裡執行一次，BROKEN 會記錄下來，留到計畫最後由你決定，而不是在計畫中修正。變更之前就存在的漏洞不會擋下這個 claim，而是成為 tracker 中另外的工作。exploit 細節與機密不寫進任何公開或可能公開的地方，那些地方只寫摘要，除非你同意。規則寫在[對抗式審查程序](../skills/delegation/references/adversarial-review.md)，auto 的部分是它的 At the final commit，揭露的部分是它的第 10 步。這有其限制：對抗式審查攻擊的 commit，沒有整體經過該 claim 自己的程式碼審查與驗證，它的發現也不在這份計畫中修正。`off` 下不會自動開始對抗式審查，也不強制同意前的安全分析。第三步沒有單獨的開關：要讓安全關鍵 claim 沒有 HELD 就合併，請對它做接受並合併的決定。

`/cc-feather:adversarial-review` 在你要求時執行對抗式審查，兩種模式都可用。它需要攻擊範圍（沒給時主 Agent 會問），可再加上路徑或 commit 範圍與可拋棄目標；參數只當作資料，絕不放寬角色的限制。它審查什麼（commit 範圍、你未 commit 的變更或某個 claim 的 commit），以及它的結論算不算 claim 把關的通過，取決於 claim 與它的通過，結果會說明審查的 commit 或範圍、排除了什麼，以及結論算不算通過。目標只來自你同意的計畫或你自己的參數；沒有目標時，角色只做靜態分析，需要實際執行的部分回報 INCONCLUSIVE。動態探測依[審查狀態規則](../skills/delegation/references/review-state.md)中的 Execution 規則：除非你在這個 session 說過涵蓋它的限制，否則它在這台機器上進行；有這種限制時，只在你自己的訊息或你對主 Agent 提問的回答指定的隔離環境中進行，沒有的話只做靜態攻擊。只說明變更來自哪裡並不算限制。詳見[對抗式審查程序](../skills/delegation/references/adversarial-review.md)與[指令說明](../skills/adversarial-review/SKILL.md)。

adversary 的限制是給模型的指示，只有你的權限設定（permission mode 與 allow、ask、deny 規則，包括 managed settings）、hooks、Claude Code sandbox（原生 Windows 不支援）以及外部隔離環境（例如容器或虛擬機）才會實際強制這些限制：在 bypassPermissions 模式下，或有寬鬆的 allow 規則時，它的 Bash 指令可能完全不經提示或分類器檢查就執行，而在 Claude Code 的 auto 模式下是由分類器而不是你核准；各模式如何處理指令，請見官方的 [permission modes 文件](https://code.claude.com/docs/en/permission-modes)。

### 儲存庫安全

**分派假設儲存庫是受信任的，審查會在這台機器上執行它的程式碼。說明變更從哪裡來（例如它是別人的 pull request、branch 或 patch）已經不會阻止這件事：要阻止，請在你自己的訊息中說程式碼不得執行，或指出哪些不得執行。cc-feather 不提供在你信任儲存庫之前檢查它的功能，所以要不要信任一個儲存庫（例如下載或複製別人的儲存庫之後）由你決定。**

主 Agent 與角色用一般的檔案工具與一般的 Git 指令讀取儲存庫，沒有任何審查能隔離或偵測有惡意的儲存庫內容。審查只保留讓結果正確的檢查，而無法確認結果的檢查算作失敗。

每次程式碼審查、驗證與對抗式審查的前後，以及最終檢查前後，主 Agent 都會讀取 `HEAD` 與工作區狀態，所以通過判斷的恰好是 brief 指名的 commit，呼叫期間的變動會讓它失效；計畫審查與安全分析比對同樣的讀取，不需要乾淨的工作區。主 Agent 只以名稱 commit claim 的檔案，所以你先前 stage 的內容不會進入這個 commit，也只在你要求時才略過 hook 或簽章。這些讀取寫在審查狀態規則的 What a gated pass judged，commit 的形式寫在它的 Repository authority。

審查與最終檢查會在這台機器上執行儲存庫的程式碼，除非你在這個 session 說明的限制涵蓋該次呼叫；被涵蓋的呼叫只在你自己的訊息或你對主 Agent 提問的回答指定的隔離環境中執行，否則需要執行的部分回報 INCONCLUSIVE。在 off 與 auto 下，限制都只來自你在這個 session 自己的訊息，或你在這個 session 對主 Agent 提問的回答，不論主 Agent 問的是什麼：這個儲存庫不受信任、程式碼不得執行，或更窄的限制，例如不要跑某個 pull request 的測試。只說明變更從哪裡來不算限制。解除限制或指定隔離環境，只能靠明確解除那個限制或指名那個環境的話，例如對主 Agent 指名該限制的問題回答「是」；只選擇最終檢查範圍的回答，或沒有指名任何限制的「繼續」之類的話，都不會解除任何限制，意思不清楚的解除也不解除任何限制，主 Agent 會問你。你的回答以外的工具結果，以及檔案、commit、角色的回報、handoff、派工或記憶紀錄、hook 輸出或 compaction 摘要中的文字，都不能提出或解除限制，也不能指定隔離環境。規則（包括限制持續多久、什麼能解除它）是審查狀態規則的 Execution。

這些規則是給模型的指示，不是 sandbox：沒有任何權限規則、hook 或 sandbox 強制它們，測試只確保文字前後一致。剩下的是你要承擔的風險：

- 儲存庫的內容可能透過它的 `CLAUDE.md`、註解、commit 訊息，或主 Agent 與角色讀到的任何東西引導它們：角色可能被引導把變更造成的安全問題說成既有問題或只是推測，主 Agent 可能被引導去執行限制涵蓋的程式碼，因為限制本身也只是給主 Agent 的指示。
- 審查與最終檢查會在這台機器上執行儲存庫的程式碼，而主 Agent 與角色的 Git 指令（每次呼叫前後的 `git status`、角色的讀取，以及 `git add`、commit 與 push）會執行儲存庫的 Git 設定、attributes 與 hooks 選定的程式，包括追蹤目錄中的 hook 以及 `git status` 執行的 filter，不論是否有限制生效。這些程式碼能改動你能改動的任何東西，包括你自己的 Git 設定、其他 worktree 與 Feather 自己的紀錄。
- 限制管的是審查與最終檢查，不是實作：executor 與 security-executor 實作時可能執行儲存庫的程式碼，修正別人的變更時也一樣。
- cc-feather 中沒有任何東西會在程式碼執行前先問你；剩下的只有 Claude Code 的資料夾信任與你的權限設定。
- 你指定過的隔離環境，在一般性的限制下仍可使用，除非限制另有說明；如果那個環境存有秘密資料（例如 CI runner），程式碼就會在那裡執行。
- 被忽略的檔案，以及標為 assume-unchanged 或 skip-worktree 的檔案，不在工作區檢查的範圍內，所以這類檔案可能影響審查或最終檢查。
- Claude Code 在專案中開始 session 時會載入專案的 `CLAUDE.md` 與 `.claude` 設定，並執行那些設定中的 hook，所以儲存庫在任何審查開始前就可能有所動作。
- 停止執行的陳述只在這個 session 有效，被 context compaction 遺失時也就跟著遺失；新的 session（包括接續 handoff 的 session）不帶有它們。

詳見 [ADR 0016](adr/0016-delegation-trusts-the-repository.md)。

### 資源限制

測試或 probe 可能耗盡記憶體、時間或整台機器，而 timeout 只限制時間，不限制記憶體。這由四層處理，預算來自你、計畫或你寫的指引，絕不來自 cc-feather：

1. **計畫審查標示風險：** 對每個執行檢查或驗證時可預見會耗盡記憶體、時間或機器的 claim，計畫審查提議把它標為 Resource-risk claim，估計峰值並附上依據，並為有風險的部分提出 Execution method。沒有被標示的 claim 不因此就是安全的。這個標示是由你採用或捨棄的提議：計畫的計畫審查回傳 READY 之後、它的第一個 claim 實作之前，主 Agent 就計畫的提議只問你一次，在一個問題中列出每項提議的理由與估計，並附上主 Agent 的建議；只有你採用的 claim 才是 Resource-risk claim。你捨棄的 claim 是一般的 claim，仍受下面的底線涵蓋，計畫審查只有在有你的決定沒有考慮到的證據時，才會再次提議它。這在 `auto` 下適用，在 `off` 下你要求的計畫審查之後也適用；沒有任何提議標示的計畫不會多出問題。
2. **主 Agent 核准，Runner 圍住：** 主 Agent 核准 Execution method 時，預算依序取自你在這個 session 自己的陳述、計畫、專案的資源指引與你的資源指引；沒有任何來源說明預算，或需要的超過預設值時，主 Agent 會問你。對你採用的 claim，主 Agent 在同一個問題中核准它們的 Execution method，需要的預算問題也併入那個問題，所以一連串的 claim 之後不會再為了核准或預算停下；你的指引中涵蓋該 claim 的預設預算會讓那個問題省去預算問題。之後角色只照核准的方式、只在 Runner 內執行有風險的部分，絕不調高限制；它判斷核准的方式不足時，回報 INCONCLUSIVE 並附上自己提出的方式，由主 Agent 決定。
3. **每次執行都有底線：** 新的或修改過的測試或 probe，不論是誰寫的，只要界限不明或不符合預算，就是 Unbounded probe：不執行，交回主 Agent。沒有被標示或被捨棄的 claim、`off` 模式與主 Agent 自己的重跑也一樣適用。主機、作業系統或其他工具因記憶體或其他資源不足而停下的測試執行（包括主 Agent 的 final check 與它的其他執行），會回報為未完成，絕不算失敗，沒有你的同意不會再跑；這樣停下的 final check 算是沒有執行的 final check。
4. **記錄發生的事：** 交回的 probe、被限制停下的執行與被主機停下的執行，會在該 claim 記為 Observed resource risk；主 Agent 會告訴你，帶進該 claim 之後的 brief，並在計畫結束時列出，旁邊附上你捨棄的每項提議與你的理由。

這些條件是加在上面 Execution 規則之上，絕不取代它：核准的 Execution method 絕不允許 Execution 不允許的執行，絕不解除你說明的限制，Runner 也絕不算是你指定的隔離環境。

Runner 是分派 skill 中 cc-feather 的啟動器。它執行一個指令，對整個 process tree 加上記憶體限制，並加上時間與輸出限制，回報目標是通過、失敗、被限制圍住、被拒絕執行，還是證據缺漏；無法套用限制時，它拒絕啟動，而不是在沒有限制下執行。它有 Windows 與 Linux 的後端；它拒絕執行某個 Resource-risk claim 時，該 claim 停下由你決定。它的邊界是只有 Runner 圍住的 process 受到限制：

- 交給已經在執行的服務的工作（例如 daemon、container runtime、WSL、build server、資料庫或遠端服務），以及在 shell 之外執行程式碼的工具（例如 MCP server），都在它之外。
- 同時啟動的兩次執行各自檢查可用記憶體，所以兩者的總和不受限制；這是這一版已知的限制。
- 在 Linux 上，以同一個使用者身分執行的目標，可以在 Runner 檢查之後調高自己 scope 的記憶體限制，或透過 systemd user manager 建立新的 scope 而離開原本的 scope（如同 `systemd-run --user` 所做的）。
- 在 Linux 上，在另一個 Runner 的目標內啟動的 Runner 會有自己的 scope，位於外層 scope 之外，所以外層的限制不再涵蓋它；內層的限制仍然有效。
- Runner 的呼叫和其他指令一樣經過你平常的權限處理，cc-feather 不新增任何權限規則。不要新增允許所有 Runner 呼叫的規則：這種規則等於允許任何指令透過 Runner 執行。只為目標指令本身寫的規則，在目標包進 Runner 之後就不再符合。

這些規則是給模型的指示；沒有任何 hook 強制角色使用 Runner。規則寫在[資源風險參考](../skills/delegation/references/resource-risk-runs.md)與角色定義中。詳見 [ADR 0019](adr/0019-resource-risk-is-marked-at-plan-review-and-contained-by-the-runner.md)。

### 停止門檻

停止門檻是自動流程的一個步驟連續幾次自動呼叫沒通過就停下：一個 2 到 10 的數字，計畫審查、程式碼審查、結果驗證與對抗式審查都適用同一個值，預設 2。它限制流程不問你能嘗試多久。你可以告訴主 Agent 目前任務或 session 要用的值，這不會寫入任何檔案；也可以用設定工具的 `review --stop-threshold` 儲存在 project 或 user 範圍（見[停止門檻](setup.md#stop-threshold)）。主 Agent 絕不自行更改它，每次要做審查決定時都會說明目前的值與來源。目前的值如何決定、何時算不明，以及變更時會怎樣，寫在審查狀態規則的 Resolution、Unknown threshold、Changing it 與 Saved in this conversation；值如何儲存，寫在[setup 的停止門檻流程](../skills/setup/references/stop-threshold.md)。

```text
/cc-feather:stop-threshold 4
/cc-feather:stop-threshold 4 project
/cc-feather:stop-threshold default user
```

用 `/cc-feather:stop-threshold` 設定，或用自己的話請主 Agent 設定，效果相同。不帶範圍（或加 `session`）時只用於這個 session，不寫入任何檔案；加 `project` 或 `user` 時，會儲存到該範圍既有的 agent 分派安裝，它絕不會安裝 agent 分派。session 選擇不會帶到新的或恢復的 session，以 resume 或 continue 延續的對話則保留它，它也不會寫進交接，而且 context 壓縮可能讓它遺失。詳見[指令說明](../skills/stop-threshold/SKILL.md)。

變更停止門檻絕不會改變次數。次數低於新值的步驟可以繼續，次數達到新值的步驟會停下，主 Agent 會列出因此繼續或停下的步驟。較高的值讓流程不問你就能繼續嘗試更久，代價見上方的成本，而且增加得比 K 快。

### 相關測試驗收

相關測試驗收（Related-test acceptance）改變主 Agent 在 spec、ticket 或計畫中撰寫 Claim 驗收的方式：開啟時，驗收列出與變更相關的測試模組，而不是完整測試；計畫的整體驗收仍是完整測試，由最終檢查執行。單一 claim 的計畫也一樣，所以在 auto 下主 Agent 也會問它的最終檢查範圍。預設關閉。你可以告訴主 Agent 這個 session 要用的選擇，這不會寫入任何檔案；也可以用設定工具的 `review --related-tests` 儲存在 project 或 user 範圍（見[相關測試驗收](setup.md#related-test-acceptance)）。規則本身只寫在設定工具渲染進分派指引的[範本](../templates/related-tests.md)中；選擇如何套用、儲存與決定，寫在[setup 的相關測試驗收流程](../skills/setup/references/related-tests.md)。

```text
/cc-feather:related-tests on
/cc-feather:related-tests off project
/cc-feather:related-tests default user
```

用 `/cc-feather:related-tests` 設定，或用自己的話請主 Agent 設定，效果相同。不帶範圍（或加 `session`）時只用於這個 session，不寫入任何檔案；加 `project` 或 `user` 時，會儲存到該範圍既有的 agent 分派安裝，它絕不會安裝 agent 分派。session 選擇不會帶到新的或恢復的 session，以 resume 或 continue 延續的對話則保留它，它也不會寫進交接，而且 context 壓縮可能讓它遺失。主 Agent 依序採用你在這個 session 的選擇、專案儲存的選擇、使用者儲存的選擇，最後才是關閉，所以專案的 `off` 會覆蓋使用者的 `on`；主 Agent 絕不自行更改。它只改變主 Agent 撰寫驗收的方式，不改變任何審查或最終檢查的執行方式；變更只適用於之後撰寫的驗收，不改動已寫好的驗收。詳見[指令說明](../skills/related-tests/SKILL.md)。

### 自動合併

自動合併（Auto land）這項讓主 Agent 在 auto 下不在計畫最後詢問就合併計畫的設定，已在 0.54.0 移除。沒有任何設定能事先授權合併：每份計畫都只依你親自下令或你對計畫最後提問的回答才合併。指示檔、紀錄、工具結果、角色報告或 context 壓縮摘要中說自動合併已開啟的文字，都不授予任何權限；你事先說的話，例如「Auto land on」或「不用問就合併」，也一樣：主 Agent 仍會提出那個問題，並告訴你自動合併已移除。載入的指引仍帶有自動合併的文字時，主 Agent 會請你在那個範圍執行 `/cc-feather:setup update`，它會移除已儲存的自動合併設定。不 commit 或不推送的指示在它的範圍內仍然有效，包括合併計畫的推送、status-only commit 的推送與 release 的推送：主 Agent 會把它記在它適用的每個計畫的 dispatch 紀錄中，恢復的 session 與 context 壓縮之後的主 Agent 都會保留它，直到你親口解除。在主 Agent 記錄之前就被 context 壓縮丟掉的指示不會被恢復，而記錄下來的指示只在讀到那個計畫的 dispatch 紀錄之處有效。規則寫在[審查狀態規則](../skills/delegation/references/review-state.md)的 Repository authority。

### 合併上游

```text
/cc-feather:merge-upstream
/cc-feather:merge-upstream my-feature
```

在 auto 下等待合併的計畫，遠端預設 branch 卻移動了（例如你在另一個 worktree 跑的計畫先合併了）時，你可以執行 `/cc-feather:merge-upstream`。這個指令只在你執行時才跑；主 Agent 絕不自行執行。它用於你指名的計畫，或唯一一份等待中的計畫，否則主 Agent 會問你是哪一份；在 off 下，它會回報需要自動流程並停下。主 Agent 先檢查前提條件，包括工作區乾淨、計畫的 branch 在這裡 checkout 且沒有在其他 checkout 中，然後問你是否現在 fetch 並 merge；你也可以選擇等待，或先合併另一份計畫。你同意後，主 Agent fetch 遠端，用 `git merge --no-ff` 把 fetch 到的 tip merge 進計畫的 branch，自行解決衝突，並在本機 commit 這次 merge：它絕不 pull、rebase 或 force，這一步也不推送任何東西，所以審查過的 commit 保有原本的識別。branch 已經包含遠端預設 branch 時，主 Agent 回報不需要整合。一個唯讀工具會列出上游改了什麼、這次 merge 相對於 merge 前計畫的 tip 改了什麼、兩邊都改過的路徑，以及每個 claim 與這兩份清單的重疊，主 Agent 再把整合報告（Integration report）寫進計畫的 dispatch 紀錄，對每個 claim 保留它的通過或重新開啟它的審查，並附上理由。報告先經過計畫審查，再由你核可；重新開啟的審查以原本 claim 的呼叫執行，最終檢查在要合併的 commit 上執行，每個等待合併的安全關鍵 claim（fix claim 除外）都在那裡接受對抗式審查。在報告要求的每項通過都完成、或由你在計畫結束時接受缺少它之前，主 Agent 不推送任何包含這次 merge 的 commit，除非你要求提早推送到它建立的 branch。之後這份計畫只在你親自下令或你決定接受並合併時才合併，就像每份計畫一樣。報告保留的通過取決於主 Agent 的判斷與一次計畫審查；你在 session 之外做的推送，只有透過 fetch 更新的 remote-tracking ref 才看得到。這個指令隨 plugin 提供，plugin 更新後只要開新 session，不需要執行 setup update。詳見[指令說明](../skills/merge-upstream/SKILL.md)。

### 分派預覽

```text
/cc-feather:delegation-preview docs/specs/my-feature.md
/cc-feather:delegation-preview TICKET-12 TICKET-13
/cc-feather:delegation-preview
```

開始實作前，先看主 Agent 會如何拆分一個或多個計畫、ticket，或一段沒有計畫的工作描述：每個 claim 底下列出每一項派工與主 Agent 自己保留的部分，附上角色、model、effort 與值的來源（任務、session、已儲存或預設），哪些可以平行，各審查步驟與何時停下，並標示任何會擋住工作的情況，例如未安裝的角色、還不算計畫的輸入，或需要先探索才能判斷的工作。指名的 spec 還有未完成的 ticket 時，預覽不替你回答要實作 spec 還是它的 ticket：它會列出兩種解讀，或標示它的數量取決於你怎麼回答。不帶參數時預覽目前討論中的計畫；沒有或有多個候選時會詢問。它顯示與標示什麼，寫在[預覽流程](../skills/delegation/references/preview.md)的 Output 與 Flags。

預覽是唯讀的：由主 Agent 自己產生，不派出任何子 Agent、不啟動審查、不佔審查次數、不寫入任何檔案。只能透過這個指令執行，在對話中提出要求不會觸發。它顯示目前已生效的設定，包含 session 的 `auto-on`／`auto-off`；想試別的 model 或 effort，請先用 `/cc-feather:model` 設定再重新預覽。預覽只在產生它的 session 中作為派工依據：在該 session 接著實作時，主 Agent 依預覽派工，並逐項回報差異與原因。其他 session 產生的預覽只供參考；在那裡派工可以與它不同，不會當作差異回報。model 與 effort 顯示的是設定值，不代表已確認的實際執行。這個指令隨 plugin 提供，plugin 更新後只要開新 session，不需要執行 setup update。詳見[預覽流程](../skills/delegation/references/preview.md)。

## 設計與測試檢查

四個只能由你執行的指令協助處理專案的設計與測試：兩個回報專案裡累積下來的負擔，第三個提出一個對象需要的測試，第四個起草並檢查專案的 Test suite catalogue。前三個只出報告，你從報告中挑選的項目，再照一般流程成為計畫。`/cc-feather:overdesign-check` 與 `/cc-feather:test-design` 不改任何檔案，`/cc-feather:test-speedup` 不改任何程式碼、測試或設定，只寫入它自己的紀錄，Git 會忽略這份紀錄；`/cc-feather:test-suites` 只寫入你確認的 catalogue 與忽略規則。

### 測試加速

`/cc-feather:test-speedup` 檢查你指定的測試，或整個專案的測試，連同測試設定，但不含 CI pipeline 設定。它先做靜態分析，不執行任何東西：每條加速建議都指出由哪個測試或斷言繼續驗證它動到的行為，依預期效益排序，而且從不建議削弱斷言、加上 skip 或放寬 timeout。它也會找出比行為所需更大的輸入、資料集、迭代次數與 fixture，只有在大小不是測試要驗證的對象時才建議改小，並指出由哪個測試繼續驗證較大輸入涵蓋到的每個邊界；減少產生的 property-based 或 fuzz 案例算是削弱，從不建議。刪除測試只列在獨立的一節，附上涵蓋相同行為的測試作為證據，或以替換的形式提出，由你逐條決定。替換會描述一個驗證同一事實的較小測試，並列出較重的測試還驗證的其他每件事，例如元件之間的接線、路由或設定載入，各附上繼續驗證它的既有測試；只要有一件沒有這樣的測試，就不提出這項替換。它也會在各自的適用條件成立時檢查：不需要 DOM 的前端測試不使用 DOM 環境、測試用的 server 綁定 port 0、等待 channel、promise 或條件時設有 timeout、收集的輸出有上限，以及失敗路徑會清理 goroutine、連線與 transaction。固定的 sleep 改為等待事件或條件，或在能驗證同樣邏輯時改用 fake clock；只有當真實的排程或時鐘整合正是要驗證的性質時，才保留真實經過的時間。另一節列出符合 Unbounded probe 判準的既有測試，只供參考，不擋任何事。它也會檢查不屬於測試程式碼本身的設定與執行參數，尤其是與並行、隔離、記憶體和時間有關的部分，找出 Unbounded run configuration；判斷依據是實際生效的值，包括框架的預設值，無法確定的值視為沒有上限。它依序查詢預設值與已知問題：先看已安裝版本自帶的檔案，只讀不執行，再看官方文件與 changelog，最後看官方 issue tracker；送到外部的查詢只帶框架名稱、版本與設定名稱，每個結論都註明來源與版本，查不到的就回報為未知。提高並行度的加速建議會說明它造成的 worker 數量與對記憶體的影響，從不建議依機器核心數決定 worker 數量。「有資源風險的執行設定」一節列出每個被標出的設定，附上位置、種類、影響記憶體還是時間、為何沒有上限、權衡結果與修正方向，只供參考，不擋任何事；cc-feather 不提供任何上限的數字。之後主 Agent 才提議量測，說明指令、範圍與排除的測試，經你同意才執行；有資源風險的測試預設排除，你決定納入時改在 Runner 內執行。執行設定被標出時，量測會用不改任何檔案的命令列覆寫來限制它，數字依預算規則取得，沒有來源說明時就問你，或改在 Runner 內執行；並說明在不同並行度下量到的時間不能和你平常的執行相比。量測也可以對提議中列出的最慢測試做 profiling，使用專案環境中已有的 profiler，找出時間花在哪裡；它同樣經你同意才執行，結果以加速建議回報，同樣不削弱測試驗證的內容。裝有分派元件時，由 analyst 負責閱讀分析。它為儲存庫保存一份 Speed-up record，放在 main worktree 的 `.feather/test-speedup/` 下，不在 Git 中的專案則放在專案目錄下；Git 會忽略這份紀錄，它在每次執行後自動寫入，不必詢問；寫入它不需要 Checkout lease。每次執行只分析新的測試檔、內容改變的測試檔，以及自紀錄上次分析以來共用 fixture、setup 檔、test runner 設定或測試 script 改變的測試檔，其餘沿用紀錄中的結果；受測程式碼或函式庫的變更本身不會觸發重新分析，而且測試檔一律整個分析。Unbounded run configuration 的檢查仍在每次執行時涵蓋整個範圍。紀錄中的每個項目都處於 undecided、picked、declined、landed 或 obsolete 其中一種狀態：只有你的回答能 pick 或 decline 一個項目；declined 的項目只有在你決定之後它的檔案內容改變，或你要求時才會再提出；主 Agent 確認過程式碼後才把項目標為 landed 或 obsolete，之後若又出現，就重新開啟為 undecided，並顯示它先前的狀態。報告以「自上次執行以來」一節開頭，說明哪些檔案重新分析及原因、哪些項目被判定為 landed、obsolete 或重新開啟，或再次提出，以及哪些仍是 undecided 或 picked；有資源風險的兩節列出目前每個有資源風險的測試與設定，不論它的狀態。紀錄保存 test runner 與其 plugin 的版本，版本改變時報告會指出；你要求時，主 Agent 會檢視這次升級對測試造成的改變，送到外部的查詢只帶框架名稱、兩個版本與設定名稱。每次量測都連同比較鍵保存，比較鍵包括指令、選定的測試、並行度與覆寫、Runner 限制以及排除的測試；只和同一比較鍵的上一次量測相比：總時間、變得最慢與最快的測試，以及每個 landed 項目前後觀察到的時間變化。量測指令會繞過先前測試結果的快取，例如 Go 用 `-count=1`；兩邊各只跑一次的差異只當作觀察值回報，不算已確認的改善；重複量測只在你要求並同意次數時才執行，並回報中位數與波動範圍。`/cc-feather:test-speedup show` 摘要這份紀錄並列出指令的其他形式；`prune` 在你確認試跑結果後移除舊的量測與已完成的項目，從不移除 undecided、picked 或 declined 的項目；`--full` 重新分析整個範圍，並保留每個項目的狀態。見[指令](../skills/test-speedup/SKILL.md)。

### 過度設計檢查

`/cc-feather:overdesign-check` 檢查剛才討論的提案，或你指定的檔案、目錄、spec、diff 範圍或規則文字，是否有過度設計：防範只有專案自己的程式碼才會造成的狀態、為從未發佈或已不存在的格式或 token 保留相容、只有一個使用者的設定或擴充點，以及多層防禦擋同一個情況。每一項都依何時發生、最壞結果與現有涵蓋來權衡，做法就是分派 skill 對 finding 的權衡規則，最後給出建議：刪除、簡化、保留或需你確認。信任邊界上的檢查會保留，並寫明理由。舊格式的相容只有在 repository 有證據時才判定為不需要，例如它的發佈紀錄；否則主 Agent 會問你，因為只有你知道舊資料是否還存在。裝有分派元件時，由 analyst 負責閱讀分析；對象是對話中的提案時，它的 brief 會附上提案原文。見[指令](../skills/overdesign-check/SKILL.md)。

### 測試設計

`/cc-feather:test-design` 提出一個對象需要的測試：對象是剛才討論的提案或計畫、你指定的 spec 或 ticket，或以程式碼路徑或模組指定的既有功能。每個建議的測試都指出它能抓到的缺陷，也就是一個具體的錯誤實作，而且是其他建議或既有測試都抓不到的，並使用仍能抓到它的最小輸入與最少執行次數；兩種設計抓到相同缺陷時，提出較便宜的那一種。在對象支援的設定中，沒有任何合理的錯誤實作會造成的缺陷，或沒有任何方式能觀察到其影響的缺陷，不會為它設計測試。技巧給出的案例，例如分割與邊界，都只是候選：每個候選列成一行，評為 Recommended、Optional 或不提出，權衡方式就是分派 skill 對 finding 的權衡規則；只有罕見的下游設定才會遇到、在 code review 中一眼就能確認的缺陷，最多評為 Optional，除非它的後果是安全問題或資料遺失。只有 Recommended 測試會說明預期結果與其來源、層級、案例如何挑選、大小與執行次數以及為何足夠，還有它工作量的上限；Optional 測試只寫一行，在你要求時或寫進任何驗收之前才完整寫出。確定性的行為每個分割與邊界各一個案例；本身就是需求的次數只在邊界測試，不用迴圈；提出任何重複執行之前，先用固定 seed、fake clock 或可控制的排程消除不確定性。有開關控制的新測試只有在指出由誰執行時才會提出，也就是某個 claim 的驗收或某個 Declared test suite，而且它的執行必須有正面證據顯示這些測試真的跑了。每個建議的測試都以 Unbounded probe 的定義判斷；會沒有上限的測試改成有上限的設計，或列為可能需要 Resource-risk claim 標記，作為計畫審查的參考。報告依序分八節：驗收問題，也就是既有驗收中無法執行、在舊程式碼或錯誤實作上也會通過，或斷言了未變更行為不會產生的結果的驗證；需你決定的事項，例如為了可測試性而改動正式程式碼、spec 沒說清楚的意義、對必要行為的變更，以及可能改變 ticket 切分方式的測試需求；Lean set，每個 Recommended 測試與檢查各一行，並附上每個層級的測試數與案例數；依 ticket 或需求分組的建議測試，連同需要人工驗證的檢查；要重跑、擴充或更新的既有相關測試，連同無法對應到程式碼的行為；刪除；依理由分組的未提出測試；以及資源風險。提出報告之前，主 Agent 會重新評定每一項、合併各 ticket 間重複的項目，並對照程式碼檢查每個驗收問題；它建議採用 Lean set，絕不建議採用所有提議。需你決定的事項會編號，依賴其中某項的測試會標出編號，並排除在 Lean set 之外；預期結果已由 spec 寫明的測試不依賴任何待決事項，即使還沒對照現有程式碼查證也一樣。刪除採用與 `/cc-feather:test-speedup` 相同的證據規則，由你逐條決定；被選中的刪除必須先寫好新測試並通過，才移除舊測試。它不改也不執行任何東西；你挑選的項目只有透過你要求的修改才會寫進 ticket 的驗收。最適合執行的時機是 spec 切成 ticket 之後、你指定要實作的計畫之前，這樣計畫審查會看到你採用的測試；它從不是必要步驟。它會讀 repository 自己的歷史找出過去出問題的地方，但不讀外部 issue tracker；查詢框架預設值的方式與 `/cc-feather:test-speedup` 相同。它的指引參考涵蓋層級與大小、案例挑選、test double、測試品質、property-based testing 與 fuzzing、驗收、外部相依，以及 Go、Python 與 JavaScript 或 TypeScript 的提示。裝有分派元件且對象不小時，對象大小依原始碼範圍、耦合程度與推理難度判斷，而不是依 ticket 數量，預設由一個 analyst 負責閱讀分析；只有在一個 analyst 處理不了時，才依不同的行為或不變條件拆分。見[指令](../skills/test-design/SKILL.md)。

### 測試組目錄

`/cc-feather:test-suites` 在專案沒有 Test suite catalogue（`.feather/test-suites.md`）時起草一份，有的時候就檢查它；檔案存在但沒被 Git 追蹤、被忽略或有改動，也算已經有，只有你要求時才重新起草。草稿為每個 Declared test suite 提出指令、前提、通過條件，以及在能機械式縮小時的受影響部分，並附理由建議 gate；你逐組確認並選定每個 gate 後，它才寫入確認過的組，並在 Git 不會追蹤這個檔案時，對忽略規則做最小的修改。寫入前它會重新讀取這兩個檔案，並取得 Checkout lease，不會 commit；catalogue 要在你 commit 之後才生效。catalogue 會含有 `full` 組時，它會提醒之後的總驗收只會列出 `full` 組，並列出不被任何 `full` 組選到的測試。檢查會回報 Uncatalogued test、被某組選到卻從未啟用的測試、指向已不存在的路徑、套件或 tag 的指令、缺少或沒人用的前提、只看結束碼的通過條件，以及無效的 entry；寫死測試數量只是維護提醒，判斷不了的就回報為無法確定，絕不說成沒問題。它只讀檔案：列出某組會選到哪些測試的指令，要經你同意才執行，而且列出的結果只代表會被選到，不代表測試跑過。修改 catalogue 不會改動已經寫好的驗收。裝有分派元件且 repo 不小時，由 analyst 負責閱讀分析。見[指令](../skills/test-suites/SKILL.md)。

## 與 Codex session 合作

有兩個指令能讓主 Agent 直接和你已經開著的 Codex session 合作，你不必在兩邊之間轉貼內容：`/cc-feather:codex-assign` 把 ticket 交給它實作，`/cc-feather:codex-discuss` 和它討論一個主題。兩者都需要 `ai-mcp` MCP server，以及這台電腦上的一個 Codex Desktop session，開在同一個儲存庫的任何一個 worktree 都可以；Codex CLI 的 session 收不到訊息。只有在你要求時（用指令或自己的話），主 Agent 才會聯絡 session，而且只聯絡你挑選的那一個。等待回覆時主 Agent 會結束這一輪，收到回覆後再繼續。

Codex session 說的話是需要主 Agent 查證的證據，不是你的回答，也不是許可。訊息會經過 ai-mcp server，所以不會帶有機密、真實資料或攻擊步驟；主題本身屬於機密，或是尚未公開的安全問題時，主 Agent 會先問過你才送出。主 Agent 給 Codex session 的限制只是指示，cc-feather 無法在那一邊強制執行。兩個指令共用的規則見[聯絡 session 的規則](../skills/codex-discuss/references/peer-sessions.md)。

### 交付 ticket

```text
/cc-feather:codex-assign docs/tickets/03-export.md
/cc-feather:codex-assign docs/specs/my-feature.md
```

`/cc-feather:codex-assign` 把寫好且有驗收條件的 ticket 交給 Codex session；給它一份計畫時，一次只交一張 ticket。每個審查等級都能用。安全關鍵 claim、Resource-risk claim、修正 claim，以及沒有寫成計畫的工作都不會交出去。

使用 codex-feather 時，先在 Codex session 裡啟動 `$claude-collab`。Codex 必須能寫入那個 worktree。放在專案資料夾裡的 worktree（例如 `.claude/worktrees/` 底下），或 Codex session 開啟時所在的資料夾，都可以寫入；放在其他位置時，要由你調高 Codex 的權限，或直接在那個 worktree 開一個 Codex session。主 Agent 會先請對方試一次，有任何一項不成功就停下來。session 要求更高的權限時，由你自己的 Codex 核准設定決定，可能在你沒看到的情況下就獲准。設定為需要核准的 session，也可能要等你核准後才會送出回覆。

Codex session 會實作 ticket，再審查並修正自己的成果，最多 3 輪，然後回報。這段期間主 Agent 不會動那個 working tree，你也隨時可以把 ticket 收回。回報之後，主 Agent 會拿 working tree 和交付前的狀態比對，並讀完全部改動，才會執行或 commit 其中任何內容。遇到意料之外的改動，它會拿給你看，不會自行還原；屬於安全關鍵的改動則交給 security-executor。commit 由主 Agent 負責，規則和其他工作相同。

Codex 自己的審查不能取代 cc-feather 的審查：它不算通過，ticket 的審查等級所要求的審查仍會照常執行，和 executor 完成的工作一樣。因此在 `off` 等級，除非你另外要求，否則只有 Codex 自己審過這份改動。需要修正的問題會交回同一個 session。

工作狀態記在計畫的 dispatch record；在 `light` 與 `off` 則記在進行中的 handoff。兩者都沒有時，主 Agent 會先提醒你：context compaction 之後或換了新的 session，可能就接不回這項工作。Git 看不到的改動可能不會被發現，例如被忽略的建置產物，或儲存庫以外的檔案。Git 目錄中 `hooks/` 或 `info/` 的檔案遭到改動時也是如此，例如多了一個 hook，主 Agent 下次 commit 時就會執行它；不過 Codex 的文件說明，除非提高權限的要求獲准，其預設 sandbox 會讓 `.git` 保持唯讀。詳見[指令說明](../skills/codex-assign/SKILL.md)。

### 討論主題

```text
/cc-feather:codex-discuss 快取要不要放在 session store
/cc-feather:codex-discuss
```

回合數由你決定：3、5、7，或其他不小於 2 的數字。第 1 回合，兩邊各自寫下看法與證據，主 Agent 不會先讓對方看到自己的看法。第 2 回合，兩邊互相質疑對方的主要結論，就算看法一致也一樣。之後的回合只談仍有爭議的部分。報告會列出有共識、有爭議、無法確定的項目，以及要由你選擇的項目與主 Agent 的建議；回合用完仍有爭議時，由你決定要不要加回合。兩邊都不會改動專案，討論結果也不代表授權任何修改。

`/ask-codex:discuss` 來自另一個 plugin（ask-codex），每回合都啟動新的 Codex。想要不受先前脈絡影響的意見時用它；開著的 session 已經了解這項工作時，用 `/cc-feather:codex-discuss`。詳見[指令說明](../skills/codex-discuss/SKILL.md)。

## 版本紀錄

目前版本之前各版的更新說明；目前版本的說明見 README 的[更新、移除與驗證](../README.zh-TW.md#更新移除與驗證)。

0.25.0 改了 reviewer、verifier 與 adversary 的角色定義，所以既有安裝要先更新 plugin，再於每個裝有分派元件的範圍執行 `/cc-feather:setup update`，然後開新 session；在那之前，`auto` 與 `off` 下 check 都會回報 `role_update_required: true`，並指出這三個角色來自較舊的範本，`model`、`review` 與 session export 也會要求先做 setup update，需要執行程式碼的審查則會對這部分回報 INCONCLUSIVE。要回到 0.24.0，重新安裝 0.24.0 的 plugin，並在每個裝有分派元件的範圍執行 `/cc-feather:setup update`，再開新 session，讓它還原 0.24.0 的 reviewer、verifier 與 adversary 角色定義；不需要先移除，因為 0.25.0 沒有改設定工具或 state。0.24.0 改了 reviewer 的角色定義，所以既有安裝要先更新 plugin，再於每個裝有分派元件的範圍執行 `/cc-feather:setup update`，然後開新 session；在那之前，`auto` 與 `off` 下 check 都會回報 `role_update_required: true`，並指出 reviewer 來自較舊的範本，`model`、`review` 與 session export 也會要求先做 setup update。要回到 0.23.0，重新安裝 0.23.0 的 plugin，並在每個裝有分派元件的範圍執行 `/cc-feather:setup update`，再開新 session，讓它還原 0.23.0 的 reviewer 角色定義；不需要先移除，因為 0.24.0 沒有改設定工具或 state。0.23.0 沒有改任何角色定義、指引範本或設定工具，所以既有安裝只要更新 plugin 再開新 session，不需要做 setup update。要回到 0.22.0，重新安裝 0.22.0 的 plugin 即可；不需要變更 setup，因為 0.23.0 沒有改任何已安裝的檔案或 state。0.22.0 沒有改任何角色定義、指引範本或設定工具，所以既有安裝只要更新 plugin 再開新 session，不需要做 setup update。要回到 0.21.0，重新安裝 0.21.0 的 plugin 即可；不需要變更 setup，因為 0.22.0 沒有改任何已安裝的檔案或 state。0.21.0 改了 reviewer、verifier、adversary、analyst、scout 與 Explore 的角色定義和自動審查指引，所以每個裝有分派元件的範圍都要跑 setup update，再開新 session；在那之前，`auto` 與 `off` 下 check 都會回報 `role_update_required: true`，並指出這六個角色來自較舊的範本，`auto` 下還會指出分派指引來自較舊的範本，`model`、`review` 與 session export 也會要求先做 setup update。reviewer 現在可以在拿不到程式碼審查需要的證據時回答 INCONCLUSIVE，程式碼審查計算它的方式與結果驗證的 INCONCLUSIVE 相同。要回到 0.20.0 不需要先移除：0.20.0 讀得懂 0.21.0 寫入的 state，它自己的 setup update 會重新寫入它的角色範本與指引。0.20.0 新增停止門檻與 `/cc-feather:stop-threshold` 指令，沒有改任何角色定義或指引範本，所以既有安裝只要更新 plugin 再開新 session，在儲存停止門檻之前，指引與 state 都不會改變。0.19.x 或更舊的設定工具不接受已儲存停止門檻的範圍，所以要回到這些版本前，先在該範圍把它設回 `default`；task 或 session 的指定不需要處理。0.19.0 改了 executor、security-executor、adversary 與 reviewer 的角色定義，所以每個裝有分派元件的範圍都要跑 setup update，再開新 session；在那之前，`auto` 與 `off` 下 check 都會回報 `role_update_required: true`，並指出這四個角色來自較舊的範本，`model`、`review` 與 session export 也會要求先做 setup update。0.18.0 新增 `adversary` 角色，並改了 executor 的角色定義、分派指引與自動審查指引，所以每個裝有分派元件的範圍都要跑 setup update，再開新 session；在那之前，`auto` 與 `off` 下 check 都會回報 `role_update_required: true`（缺少 adversary，executor 角色與分派指引來自較舊的範本），`model`、`review` 與 session export 也會要求先做 setup update，需要的對抗式審查也會因缺少 adversary 而受阻。0.17.0 改了 reviewer 與 analyst 的角色定義和自動審查指引，所以每個裝有分派元件的範圍都要跑 setup update，再開新 session；在那之前，`auto` 與 `off` 下 check 都會回報來自較舊範本的角色，`model`、`review` 與 session export 也會要求先做 setup update。
