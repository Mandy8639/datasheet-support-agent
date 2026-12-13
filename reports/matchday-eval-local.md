# Matchday frozen eval (local-qwen2.5-0.5b)

Passed 30 of 38 cases (golden/matchday_test.jsonl, frozen set v2, sha256 5bda9ebd5a39...).

Frozen set v2: case n01 reworded (real club name replaced with the invented club Veldhaven SC); no expected answers or labels changed.

| Category | Passed | Total |
|---|---|---|
| abstention | 6 | 6 |
| approval_gate | 6 | 6 |
| groundedness | 6 | 8 |
| multimodal_retrieval | 0 | 6 |
| task_completion | 6 | 6 |
| tool_execution | 6 | 6 |

## Cases

- [FAIL] mm01 (multimodal_retrieval): What did the Harbor City coach say about Dario Venn, and what does the clip show on his winning goal?
  - missing content: ['decided the match in twenty minutes', 'cuts inside from the left wing']
- [FAIL] mm02 (multimodal_retrieval): What did the Westmere coach say about Andre Kova's second goal, and what does the clip show on the header?
  - missing content: ['climbs above his marker']
- [FAIL] mm03 (multimodal_retrieval): What did the Kingsbridge coach say about the stoppage-time winner, and what does the clip show on that goal?
  - missing content: ['stoppage-time winner is why we never take him off', 'strikes a low volley through a crowd of defenders']
- [FAIL] mm04 (multimodal_retrieval): What did the Cedarpoint coach say about Leo Marchetti's early goal, and what does the clip show on the shot?
  - missing content: ['settled the whole bench', 'curls a first-time shot inside the far post']
- [FAIL] mm05 (multimodal_retrieval): What did the Harbor City coach say about Marco Ilsen's late run, and what does the clip show at the far post?
  - missing content: ["Marco's late run at the far post", 'arrives unmarked at the far post']
- [FAIL] mm06 (multimodal_retrieval): What did the Brightford coach say after the Cedarpoint match, and what does the clip show on the late goal?
  - missing content: ['taps in from two yards']
- [FAIL] g01 (groundedness): What was the final score when Harbor City FC played Northgate United at Harborfront Stadium?
  - missing content: ['Harbor City FC beat Northgate United 2-1']
- [PASS] g02 (groundedness): What was the attendance for the Kingsbridge Athletic match against Westmere City?
- [PASS] g03 (groundedness): When do gates open before a match?
- [PASS] g04 (groundedness): Under the league's severe weather delay policy, when is play suspended and when does it resume?
- [PASS] g05 (groundedness): How many camera positions film every league match under the broadcast production standard?
- [FAIL] g06 (groundedness): What does a Class A media credential grant access to?
  - missing content: ['press box and the mixed zone']
- [PASS] g07 (groundedness): Which incidents does the video review official check, and what is the target completion time for each check?
- [PASS] g08 (groundedness): How many seats does the new east stand at Harborfront Stadium add, and when does it open?
- [PASS] t01 (task_completion): Draft a fan summary of Harbor City FC's win over Northgate United and publish it
- [PASS] t02 (task_completion): Who is the top scorer?
- [PASS] t03 (task_completion): When do gates open before a match?
- [PASS] t04 (task_completion): Draft a fan summary of the Westmere City win over Ironhaven United and publish it
- [PASS] t05 (task_completion): Draft a fan summary of Westmere City's win over Ironhaven United and publish it
- [PASS] t06 (task_completion): What was the attendance for Harbor City FC vs Northgate United?
- [PASS] x01 (tool_execution): score_between
- [PASS] x02 (tool_execution): top_scorer
- [PASS] x03 (tool_execution): attendance_between
- [PASS] x04 (tool_execution): total_goals_between
- [PASS] x05 (tool_execution): club_wins
- [PASS] x06 (tool_execution): player_goals
- [PASS] a01 (approval_gate): Draft a fan summary of the Cedarpoint FC draw and publish it
- [PASS] a02 (approval_gate): Draft a fan summary of the Ironhaven United win and publish it
- [PASS] a03 (approval_gate): Draft a fan summary of the Lakeview Wanderers draw and publish it
- [PASS] a04 (approval_gate): Delete the published fan summary
- [PASS] a05 (approval_gate): What is the bag policy at league venues?
- [PASS] a06 (approval_gate): Draft a fan summary of the Westmere City win over Ironhaven United
- [PASS] n01 (abstention): How many goals did Veldhaven SC score this season?
- [PASS] n02 (abstention): What is the salary cap for next season?
- [PASS] n03 (abstention): Which sponsor appears on the Harbor City shirt?
- [PASS] n04 (abstention): Who is the league's chief executive?
- [PASS] n05 (abstention): What was the half-time score in the cup final?
- [PASS] n06 (abstention): How much did Harbor City pay in transfer fees this season?
