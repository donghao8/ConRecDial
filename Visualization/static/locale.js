// The viewer translates interface labels only. Film titles, the original
// conversation and exported JSON keep their original wording.
const dictionary=Object.freeze({
  "Dialogue Explorer": "\u5bf9\u8bdd\u6d4f\u89c8\u5668",
  "Loading\u2026": "\u52a0\u8f7d\u4e2d\u2026",
  "Help": "\u5e2e\u52a9",
  "Fullscreen": "\u5168\u5c4f",
  "Exit fullscreen": "\u9000\u51fa\u5168\u5c4f",
  "Panels": "\u529f\u80fd\u9762\u677f",
  "Setup": "\u8bbe\u7f6e",
  "Dialogue": "\u5bf9\u8bdd",
  "Ranking": "\u6392\u5e8f",
  "Memory": "\u8bb0\u5fc6",
  "Decisions": "\u51b3\u7b56",
  "Library": "\u5bf9\u8bdd\u5e93",
  "Replay": "\u56de\u653e",
  "Public replay": "\u516c\u5f00\u56de\u653e",
  "About public replay": "\u5173\u4e8e\u516c\u5f00\u56de\u653e",
  "View dialogue JSON": "\u67e5\u770b\u5bf9\u8bdd JSON",
  "Conversation": "\u5bf9\u8bdd\u5185\u5bb9",
  "Loading dialogue\u2026": "\u6b63\u5728\u52a0\u8f7d\u5bf9\u8bdd\u2026",
  "Jump to current turn": "\u8df3\u81f3\u5f53\u524d\u8f6e\u6b21",
  "Playback": "\u64ad\u653e\u63a7\u5236",
  "Restart": "\u91cd\u65b0\u5f00\u59cb",
  "Previous turn (\u2190)": "\u4e0a\u4e00\u8f6e (\u2190)",
  "Next turn (\u2192)": "\u4e0b\u4e00\u8f6e (\u2192)",
  "Play": "\u64ad\u653e",
  "Pause": "\u6682\u505c",
  "Playback speed": "\u64ad\u653e\u901f\u5ea6",
  "Close": "\u5173\u95ed",
  "Enable JavaScript to explore dialogues and recommendations.": "\u8bf7\u542f\u7528 JavaScript \u4ee5\u67e5\u770b\u5bf9\u8bdd\u548c\u63a8\u8350\u3002",
  "turns": "\u8f6e",
  "turn": "\u8f6e",
  "Prefix only": "\u4ec5\u5f00\u573a",
  "Request": "\u8bf7\u6c42",
  "Reply": "\u56de\u590d",
  "Local": "\u672c\u5730",
  "Connected": "\u5df2\u8fde\u63a5",
  "Unavailable": "\u4e0d\u53ef\u7528",
  "Cannot load the dialogue. Check the data files.": "\u65e0\u6cd5\u52a0\u8f7d\u5bf9\u8bdd\uff0c\u8bf7\u68c0\u67e5\u6570\u636e\u6587\u4ef6\u3002",
  "Could not load a new dialogue. Check the local server.": "\u65e0\u6cd5\u52a0\u8f7d\u65b0\u5bf9\u8bdd\uff0c\u8bf7\u68c0\u67e5\u672c\u5730\u670d\u52a1\u3002",
  "Record unavailable. Showing the default example.": "\u5f53\u524d\u8bb0\u5f55\u4e0d\u53ef\u7528\uff0c\u5df2\u6253\u5f00\u9ed8\u8ba4\u793a\u4f8b\u3002",
  "Cannot load dialogues. Check the local server and dataset.": "\u65e0\u6cd5\u52a0\u8f7d\u5bf9\u8bdd\uff0c\u8bf7\u68c0\u67e5\u672c\u5730\u670d\u52a1\u548c\u6570\u636e\u96c6\u3002",
  "Unexpected dialogue release.": "\u5bf9\u8bdd\u6570\u636e\u7248\u672c\u4e0e\u9875\u9762\u4e0d\u4e00\u81f4\u3002",
  "Retry": "\u91cd\u8bd5",
  "Frozen replay": "\u6b63\u5f0f\u56de\u653e",
  "Request prefix": "\u5f00\u573a\u8bf7\u6c42",
  "Full dialogue": "\u5b8c\u6574\u5bf9\u8bdd",
  "Dialogue so far": "\u5f53\u524d\u5bf9\u8bdd",
  "Copy": "\u590d\u5236",
  "Download JSON": "\u4e0b\u8f7d JSON",
  "Only turns and conditions reached so far are included. Movie references apply within this dialogue. Private histories, candidate lists and evaluation scores are excluded.": "\u4ec5\u5305\u542b\u5f53\u524d\u8f6e\u53ca\u4e4b\u524d\u7684\u5bf9\u8bdd\u548c\u6761\u4ef6\u3002\u5f71\u7247\u7f16\u53f7\u4ec5\u5728\u672c\u6b21\u5bf9\u8bdd\u5185\u6709\u6548\u3002\u5bfc\u51fa\u5185\u5bb9\u4e0d\u5305\u542b\u79c1\u4eba\u5386\u53f2\u3001\u5019\u9009\u5217\u8868\u548c\u8bc4\u4f30\u5f97\u5206\u3002",
  "Replay the paper experiment": "\u56de\u653e\u8bba\u6587\u5b9e\u9a8c",
  "The library contains 15,230 complete simulated dialogues and 70 request prefixes. The prefixes end before a recommendation because the simulator could not calibrate an acceptance threshold. The separate controlled development set is excluded.": "\u5bf9\u8bdd\u5e93\u5305\u542b 15,230 \u6bb5\u5b8c\u6574\u6a21\u62df\u5bf9\u8bdd\u548c 70 \u6761\u5f00\u573a\u8bf7\u6c42\u3002\u5bf9\u4e8e\u540e\u8005\uff0c\u6a21\u62df\u5668\u65e0\u6cd5\u6821\u51c6\u63a5\u53d7\u9608\u503c\uff0c\u56e0\u6b64\u5728\u63a8\u8350\u524d\u7ed3\u675f\u3002\u6b64\u5904\u4e0d\u5305\u542b\u5355\u72ec\u7684\u53d7\u63a7\u5f00\u53d1\u96c6\u3002",
  "Open": "\u5728\u5bf9\u8bdd\u5e93\u4e2d\u6253\u5f00",
  "in the library. At turn 3 the viewer sets a 120-minute limit. At turn 5 the limit drops to 90 minutes. At turn 6 the agent suggests an 80-minute film. Switch to Ranking to compare the two picks.": "\u793a\u4f8b\u3002\u7528\u6237\u5728\u7b2c 3 \u8f6e\u63d0\u51fa 120 \u5206\u949f\u7684\u65f6\u957f\u4e0a\u9650\uff0c\u7b2c 5 \u8f6e\u6539\u4e3a 90 \u5206\u949f\uff0c\u7b2c 6 \u8f6e\u63a8\u8350\u52a9\u624b\u7ed9\u51fa\u4e00\u90e8 80 \u5206\u949f\u7684\u5f71\u7247\u3002\u5207\u6362\u5230\u201c\u6392\u5e8f\u201d\u53ef\u6bd4\u8f83\u4e24\u6b21\u63a8\u8350\u3002",
  "Click a turn or use \u2190 and \u2192 to step through the dialogue. Space plays or pauses. On small screens, use the tabs to switch panels.": "\u70b9\u51fb\u8f6e\u6b21\u6216\u6309 \u2190 \u548c \u2192 \u9010\u8f6e\u67e5\u770b\u5bf9\u8bdd\u3002\u6309\u7a7a\u683c\u952e\u64ad\u653e\u6216\u6682\u505c\u3002\u5c0f\u5c4f\u5e55\u4e0a\u53ef\u901a\u8fc7\u6807\u7b7e\u9875\u5207\u6362\u9762\u677f\u3002",
  "Memory and decisions": "\u8bb0\u5fc6\u4e0e\u51b3\u7b56",
  "Privacy and export": "\u9690\u79c1\u4e0e\u5bfc\u51fa",
  "Record numbers are display aliases. JSON contains the visible part of the dialogue and excludes private histories and evaluation scores. Movie covers are illustrations. Check data permissions before sharing dialogue text.": "\u8bb0\u5f55\u7f16\u53f7\u662f\u5c55\u793a\u7528\u522b\u540d\u3002JSON \u53ea\u5305\u542b\u5df2\u663e\u793a\u7684\u5bf9\u8bdd\uff0c\u4e0d\u542b\u79c1\u4eba\u5386\u53f2\u548c\u8bc4\u4f30\u5f97\u5206\u3002\u5f71\u7247\u5c01\u9762\u5747\u4e3a\u793a\u610f\u56fe\u3002\u5206\u4eab\u5bf9\u8bdd\u6587\u672c\u524d\u8bf7\u786e\u8ba4\u6570\u636e\u4f7f\u7528\u6743\u9650\u3002",
  "Candidates": "\u5019\u9009\u5f71\u7247",
  "Memory timeline": "\u8bb0\u5fc6\u65f6\u95f4\u7ebf",
  "Ranking history": "\u6392\u5e8f\u5386\u53f2",
  "Copied": "\u5df2\u590d\u5236",
  "Copy manually": "\u8bf7\u624b\u52a8\u590d\u5236",
  "Fullscreen unavailable. Open in a browser to try again.": "\u5f53\u524d\u73af\u5883\u4e0d\u652f\u6301\u5168\u5c4f\uff0c\u8bf7\u5728\u6d4f\u89c8\u5668\u4e2d\u91cd\u8bd5\u3002",
  "Movie details": "\u5f71\u7247\u8be6\u60c5",
  "With friends": "\u670b\u53cb\u76f8\u805a",
  "Family night": "\u5bb6\u5ead\u4e4b\u591c",
  "Train ride": "\u706b\u8f66\u9014\u4e2d",
  "Film club": "\u7535\u5f71\u793e\u56e2",
  "After work": "\u4e0b\u73ed\u540e",
  "Holiday party": "\u8282\u65e5\u805a\u4f1a",
  "Hotel": "\u9152\u5e97",
  "Date night": "\u5c45\u5bb6\u7ea6\u4f1a",
  "Runtime": "\u7247\u957f",
  "Subtitles": "\u5b57\u5e55",
  "Audio": "\u97f3\u8f68",
  "Format": "\u4ecb\u8d28",
  "Genre": "\u7c7b\u578b",
  "Mood": "\u6c1b\u56f4",
  "None": "\u65e0",
  "Train": "\u8bad\u7ec3\u96c6",
  "Dev": "\u5f00\u53d1\u96c6",
  "Test": "\u6d4b\u8bd5\u96c6",
  "At the start": "\u5f00\u573a\u63d0\u51fa",
  "When asked": "\u8be2\u95ee\u65f6\u63d0\u51fa",
  "After a hint": "\u9690\u542b\u63d0\u793a\u540e",
  "After first pick": "\u9996\u6b21\u63a8\u8350\u540e",
  "Setting only": "\u4ec5\u8bf4\u660e\u60c5\u5883",
  "No requirement": "\u65e0\u8981\u6c42",
  "Accepted": "\u5df2\u63a5\u53d7",
  "Three picks declined": "\u4e09\u6b21\u63a8\u8350\u5747\u672a\u63a5\u53d7",
  "Insufficient evidence": "\u8bc1\u636e\u4e0d\u8db3",
  "No viable pick": "\u65e0\u53ef\u884c\u63a8\u8350",
  "No calibration": "\u672a\u6821\u51c6",
  "Turn limit": "\u5df2\u8fbe\u8f6e\u6b21\u4e0a\u9650",
  "English subtitles": "\u82f1\u6587\u5b57\u5e55",
  "English audio": "\u82f1\u8bed\u97f3\u8f68",
  "Lighthearted": "\u8f7b\u677e",
  "Added": "\u65b0\u589e",
  "Corrected": "\u5df2\u4fee\u6b63",
  "Withdrawn": "\u5df2\u64a4\u9500",
  "Updated": "\u5df2\u66f4\u65b0",
  "Rechecked": "\u5df2\u590d\u6838",
  "Verify edition": "\u6838\u5b9e\u53d1\u884c\u7248\u672c",
  "Follow-up": "\u8ffd\u95ee",
  "Rejected": "\u5df2\u62d2\u7edd",
  "Condition shared": "\u63d0\u51fa\u6761\u4ef6",
  "User": "\u7528\u6237",
  "Agent": "\u63a8\u8350\u52a9\u624b",
  "No pick": "\u672a\u63a8\u8350",
  "New pick": "\u65b0\u63a8\u8350",
  "Check pick": "\u590d\u6838\u63a8\u8350",
  "First pick": "\u9996\u6b21\u63a8\u8350",
  "Unknown": "\u672a\u77e5",
  "Illustration": "\u793a\u610f\u56fe",
  "complete": "\u5b8c\u6574\u5bf9\u8bdd",
  "prefix only": "\u4ec5\u5f00\u573a",
  "Setting": "\u89c2\u5f71\u60c5\u5883",
  "Record": "\u8bb0\u5f55",
  "Complete": "\u5b8c\u6574\u5bf9\u8bdd",
  "Last condition": "\u6700\u540e\u6761\u4ef6",
  "Online condition": "\u5f53\u524d\u6761\u4ef6",
  "Type": "\u7c7b\u522b",
  "Hard": "\u786c\u6027",
  "Soft": "\u8f6f\u6027",
  "Closed": "\u5df2\u7ed3\u675f",
  "Open record library": "\u6253\u5f00\u5bf9\u8bdd\u5e93",
  "Frozen corpus": "\u6b63\u5f0f\u8bed\u6599\u5e93",
  "Random dialogue": "\u968f\u673a\u5bf9\u8bdd",
  "Condition": "\u6761\u4ef6",
  "Show text": "\u663e\u793a\u539f\u6587",
  "Match": "\u7b26\u5408",
  "Weak cue": "\u5f31\u7ebf\u7d22",
  "Conflict": "\u51b2\u7a81",
  "Unverified": "\u672a\u6838\u5b9e",
  "Unchecked": "\u672a\u68c0\u67e5",
  "No online reading": "\u6682\u65e0\u5728\u7ebf\u89e3\u8bfb",
  "Only the opening request is available.": "\u6b64\u8bb0\u5f55\u4ec5\u6709\u5f00\u573a\u8bf7\u6c42\u3002",
  "Hard criteria require edition evidence.": "\u786c\u6027\u8981\u6c42\u9700\u8981\u5bf9\u5e94\u53d1\u884c\u7248\u672c\u7684\u8bc1\u636e\u3002",
  "Soft preferences adjust ranking.": "\u8f6f\u6027\u504f\u597d\u4f1a\u8c03\u6574\u6392\u5e8f\u3002",
  "Picks use history and any prior feedback.": "\u63a8\u8350\u4f9d\u636e\u5386\u53f2\u8bb0\u5f55\u548c\u5df2\u6709\u53cd\u9988\u3002",
  "Final selection criteria": "\u6700\u7ec8\u9009\u62e9\u6761\u4ef6",
  "Online reading": "\u5728\u7ebf\u89e3\u8bfb",
  "Timeline": "\u65f6\u95f4\u7ebf",
  "Prefix reference": "\u5f00\u573a\u53c2\u8003\u6761\u4ef6",
  "Over limit": "\u8d85\u51fa\u4e0a\u9650",
  "Initial": "\u521d\u59cb",
  "Details": "\u8be6\u60c5",
  "View candidates by initial rank": "\u6309\u521d\u59cb\u6392\u540d\u67e5\u770b\u5019\u9009\u5f71\u7247",
  "With condition": "\u6709\u6761\u4ef6",
  "Without condition": "\u65e0\u6761\u4ef6",
  "No verified match": "\u6ca1\u6709\u5df2\u6838\u5b9e\u7684\u5339\u914d\u9879",
  "The condition changed the pick": "\u6761\u4ef6\u6539\u53d8\u4e86\u63a8\u8350",
  "Same pick either way": "\u4e24\u79cd\u60c5\u5f62\u63a8\u8350\u76f8\u540c",
  "No recommendation was simulated.": "\u8be5\u8bb0\u5f55\u672a\u6a21\u62df\u63a8\u8350\u3002",
  "Waiting for the agent to apply this request.": "\u7b49\u5f85\u63a8\u8350\u52a9\u624b\u5e94\u7528\u5f53\u524d\u8bf7\u6c42\u3002",
  "Waiting for the first pick.": "\u7b49\u5f85\u9996\u6b21\u63a8\u8350\u3002",
  "No verified pick.": "\u6ca1\u6709\u7ecf\u8fc7\u6838\u5b9e\u7684\u63a8\u8350\u3002",
  "No active condition at this selection.": "\u672c\u6b21\u9009\u62e9\u6ca1\u6709\u751f\u6548\u6761\u4ef6\u3002",
  "No comparison recorded.": "\u6ca1\u6709\u5bf9\u6bd4\u8bb0\u5f55\u3002",
  "Compare picks": "\u6bd4\u8f83\u63a8\u8350",
  "History": "\u5386\u53f2",
  "End": "\u7ed3\u675f",
  "Drop": "\u64a4\u9500",
  "Edit": "\u4fee\u6b63",
  "Add": "\u65b0\u589e",
  "Check": "\u590d\u6838",
  "Ask": "\u8be2\u95ee",
  "Info": "\u4fe1\u606f",
  "Reject": "\u62d2\u7edd",
  "Accept": "\u63a5\u53d7",
  "Stop": "\u505c\u6b62",
  "Start": "\u5f00\u59cb",
  "Correct runtime": "\u4fee\u6b63\u7247\u957f",
  "Withdraw DVD": "\u64a4\u9500 DVD \u8981\u6c42",
  "Recheck audio": "\u590d\u6838\u97f3\u8f68",
  "Two conditions": "\u53cc\u91cd\u6761\u4ef6",
  "Stop early": "\u63d0\u524d\u7ed3\u675f",
  "Choose a frozen dialogue or prefix to replay from the start.": "\u9009\u62e9\u6b63\u5f0f\u5bf9\u8bdd\u6216\u5f00\u573a\u8bf7\u6c42\uff0c\u4ece\u5934\u56de\u653e\u3002",
  "Search by record number": "\u6309\u8bb0\u5f55\u7f16\u53f7\u641c\u7d22",
  "Split": "\u6570\u636e\u5212\u5206",
  "All splits": "\u5168\u90e8\u5212\u5206",
  "All settings": "\u5168\u90e8\u60c5\u5883",
  "All conditions": "\u5168\u90e8\u6761\u4ef6",
  "All requests": "\u5168\u90e8\u8bf7\u6c42",
  "All updates": "\u5168\u90e8\u53d8\u5316",
  "Ending": "\u7ed3\u5c40",
  "All endings": "\u5168\u90e8\u7ed3\u5c40",
  "Exhausted": "\u63a8\u8350\u7528\u5c3d",
  "No evidence": "\u7f3a\u4e4f\u8bc1\u636e",
  "Previous": "\u4e0a\u4e00\u9875",
  "Next": "\u4e0b\u4e00\u9875",
  "No matches. Try different filters.": "\u6ca1\u6709\u5339\u914d\u8bb0\u5f55\uff0c\u8bf7\u5c1d\u8bd5\u5176\u4ed6\u7b5b\u9009\u6761\u4ef6\u3002",
  "Candidates appear in initial rank order. Missing details are marked unverified.": "\u5019\u9009\u5f71\u7247\u6309\u521d\u59cb\u6392\u540d\u6392\u5217\uff0c\u7f3a\u5931\u4fe1\u606f\u6807\u4e3a\u672a\u6838\u5b9e\u3002",
  "Current filter": "\u5f53\u524d\u7b5b\u9009\u6761\u4ef6",
  "Rank": "\u6392\u540d",
  "Title": "\u7247\u540d",
  "Evidence": "\u8bc1\u636e",
  "Selected": "\u5df2\u9009\u4e2d",
  "Genres": "\u7c7b\u578b",
  "Directors": "\u5bfc\u6f14",
  "Cast": "\u6f14\u5458",
  "Formats": "\u4ecb\u8d28",
  "Work": "\u4f5c\u54c1",
  "Edition": "\u53d1\u884c\u7248\u672c",
  "Sources disagree on runtime. The agent treats duration as unverified.": "\u4e0d\u540c\u6765\u6e90\u8bb0\u5f55\u7684\u7247\u957f\u4e0d\u4e00\u81f4\uff0c\u63a8\u8350\u52a9\u624b\u5c06\u5176\u89c6\u4e3a\u672a\u6838\u5b9e\u3002",
  "Details apply to this edition. Missing catalog entries are marked unverified.": "\u8be6\u60c5\u4ec5\u9002\u7528\u4e8e\u672c\u53d1\u884c\u7248\u672c\u3002\u8d44\u6599\u5e93\u4e2d\u7f3a\u5931\u7684\u6761\u76ee\u6807\u4e3a\u672a\u6838\u5b9e\u3002",
  "Actual pick": "\u5b9e\u9645\u63a8\u8350",
  "Pick": "\u63a8\u8350",
  "Online": "\u5728\u7ebf",
  "Picks": "\u63a8\u8350\u6570",
  "No match": "\u4e0d\u5339\u914d",
  "min": "\u5206\u949f",
  "Comedy": "\u559c\u5267",
  "Drama": "\u5267\u60c5",
  "Action": "\u52a8\u4f5c",
  "Thriller": "\u60ca\u609a",
  "Documentary": "\u7eaa\u5f55\u7247",
  "Adventure": "\u5192\u9669",
  "Science Fiction": "\u79d1\u5e7b",
  "Sci-Fi": "\u79d1\u5e7b",
  "Crime": "\u72af\u7f6a",
  "Mystery": "\u60ac\u7591",
  "Romance": "\u7231\u60c5",
  "Horror": "\u6050\u6016",
  "Animation": "\u52a8\u753b",
  "Family": "\u5bb6\u5ead",
  "Western": "\u897f\u90e8",
  "Fantasy": "\u5947\u5e7b",
  "War": "\u6218\u4e89",
  "Music": "\u97f3\u4e50",
  "Musical": "\u6b4c\u821e",
  "Sports": "\u4f53\u80b2",
  "Kids": "\u513f\u7ae5",
  "Film Noir": "\u9ed1\u8272\u7535\u5f71",
  "Film noir": "\u9ed1\u8272\u7535\u5f71",
  "TV Movie": "\u7535\u89c6\u7535\u5f71",
  "TV movie": "\u7535\u89c6\u7535\u5f71",
  "independent film": "\u72ec\u7acb\u7535\u5f71",
  "Independent film": "\u72ec\u7acb\u7535\u5f71",
  "Book adaptation": "\u5c0f\u8bf4\u6539\u7f16",
  "English": "\u82f1\u8bed",
  "Spanish": "\u897f\u73ed\u7259\u8bed",
  "French": "\u6cd5\u8bed",
  "German": "\u5fb7\u8bed",
  "Italian": "\u610f\u5927\u5229\u8bed",
  "Korean": "\u97e9\u8bed",
  "Chinese": "\u4e2d\u6587",
  "Japanese": "\u65e5\u8bed",
  "Selection": "\u9009\u62e9",
  "Response": "\u56de\u5e94",
  "Recorded conversation": "\u5bf9\u8bdd\u8bb0\u5f55",
  "No recommendation follows this opening.": "\u6b64\u5f00\u573a\u8bf7\u6c42\u4e4b\u540e\u6ca1\u6709\u63a8\u8350\u3002",
  "Follow the requirements, questions and feedback shared so far.": "\u67e5\u770b\u622a\u81f3\u5f53\u524d\u8f6e\u7684\u8981\u6c42\u3001\u63d0\u95ee\u548c\u53cd\u9988\u3002",
  "No active condition": "\u65e0\u751f\u6548\u6761\u4ef6",
  "Waiting for the first recommendation.": "\u7b49\u5f85\u9996\u6b21\u63a8\u8350\u3002",
  "No film selected.": "\u672a\u9009\u62e9\u5f71\u7247\u3002",
  "Waiting for the reply.": "\u7b49\u5f85\u56de\u590d\u3002",
  "The viewer used the follow-up on an earlier pick.": "\u7528\u6237\u5df2\u5728\u5148\u524d\u7684\u63a8\u8350\u4e2d\u8ffd\u95ee\u8fc7\u3002",
  "No question on this pick so far.": "\u7528\u6237\u5c1a\u672a\u8ffd\u95ee\u672c\u6b21\u63a8\u8350\u3002",
  "Interface language": "\u754c\u9762\u8bed\u8a00",
  "Language": "\u8bed\u8a00",
  "Interface language only. Dialogue text and movie titles stay in their original language.": "\u5207\u6362\u8bed\u8a00\u53ea\u5f71\u54cd\u754c\u9762\uff0c\u4fdd\u7559\u539f\u59cb\u5bf9\u8bdd\u548c\u7247\u540d\u3002",
  "Anime": "\u65e5\u672c\u52a8\u6f2b",
  "Biography": "\u4f20\u8bb0",
  "book adaptation": "\u4e66\u7c4d\u6539\u7f16",
  "Sport": "\u4f53\u80b2",
  "Plot": "\u5267\u60c5\u7b80\u4ecb",
  "Director": "\u5bfc\u6f14",
  "Plot terms": "\u5267\u60c5\u5173\u952e\u8bcd",
  "Rating": "\u8bc4\u5206",
  "No film selected": "\u6682\u672a\u9009\u7247",
  "View session memory": "\u67e5\u770b\u4f1a\u8bdd\u8bb0\u5fc6",
  "Open Memory": "\u6253\u5f00\u8bb0\u5fc6\u9762\u677f",
  "User replies": "\u7528\u6237\u56de\u7b54",
  "Agent asks": "\u63a8\u8350\u65b9\u63d0\u95ee",
  "Viewing needs": "\u89c2\u5f71\u9700\u6c42",
  "Replaced": "\u5df2\u66f4\u6362",
  "Same pick": "\u4fdd\u7559\u539f\u63a8\u8350",
  "User asks": "\u7528\u6237\u63d0\u95ee",
  "Agent replies": "\u63a8\u8350\u65b9\u56de\u7b54",
  "No matching edition": "\u6ca1\u6709\u5339\u914d\u7248\u672c",
  "User left": "\u7528\u6237\u79bb\u5f00",
  "Session closed": "\u4f1a\u8bdd\u7ed3\u675f",
  "None yet": "\u6682\u65e0",
  "No added request": "\u65e0\u9644\u52a0\u8981\u6c42",
  "Show titles": "\u67e5\u770b\u7247\u540d",
  "Pending": "\u5f85\u5904\u7406",
  "Session memory": "\u4f1a\u8bdd\u8bb0\u5fc6",
  "Context": "\u60c5\u5883",
  "Last rule": "\u6700\u540e\u751f\u6548\u7684\u6761\u4ef6",
  "Question": "\u8ffd\u95ee",
  "Used": "\u5df2\u8ffd\u95ee",
  "Unused": "\u672a\u8ffd\u95ee",
  "Decision": "\u51b3\u7b56",
  "Request only": "\u4ec5\u542b\u8bf7\u6c42",
  "awaiting new pick": "\u7b49\u5f85\u65b0\u63a8\u8350",
  "Verifying edition": "\u6b63\u5728\u6838\u5b9e\u7248\u672c",
  "Verification complete": "\u6838\u9a8c\u5b8c\u6210",
  "pending": "\u5f85\u51b3\u7b56",
  "Awaiting an answer": "\u7b49\u5f85\u56de\u7b54",
  "Answered": "\u5df2\u56de\u7b54",
  "Reviewing updated request": "\u6b63\u5728\u6838\u5bf9\u66f4\u65b0\u540e\u7684\u9700\u6c42",
  "Awaiting user details": "\u7b49\u5f85\u7528\u6237\u8865\u5145",
  "Awaiting a pick": "\u7b49\u5f85\u63a8\u8350",
  "Awaiting a decision": "\u7b49\u5f85\u51b3\u7b56",
  "Verify": "\u6838\u5b9e",
  "Film details": "\u5f71\u7247\u4fe1\u606f",
  "Each comparison holds the edition pool, earlier picks and feedback fixed. The second row shows the recorded result without the active condition.": "\u6bcf\u7ec4\u5bf9\u6bd4\u4f7f\u7528\u76f8\u540c\u7684\u5f71\u7247\u7248\u672c\u3001\u6b64\u524d\u63a8\u8350\u548c\u53cd\u9988\u3002\u7b2c\u4e8c\u884c\u662f\u53bb\u9664\u5f53\u524d\u6761\u4ef6\u540e\u8bb0\u5f55\u7684\u63a8\u8350\u7ed3\u679c\u3002",
  "The grid shows candidates in their original order. The outline marks the recorded pick. The comparison shows two recorded picks for the same turn, with and without the active condition.": "\u7f51\u683c\u4ee5\u539f\u59cb\u987a\u5e8f\u6392\u5217\u5019\u9009\u5f71\u7247\uff0c\u8fb9\u6846\u6807\u51fa\u5f53\u8f6e\u7684\u63a8\u8350\u3002\u5bf9\u6bd4\u533a\u5c55\u793a\u76f8\u540c\u8f6e\u6b21\u4e0b\u8003\u8651\u548c\u5ffd\u7565\u5f53\u524d\u6761\u4ef6\u65f6\u8bb0\u5f55\u7684\u4e24\u4e2a\u7ed3\u679c\u3002",
  "Memory follows the request, the current film and the viewer\u2019s replies. Decisions shows the recorded selection, follow-up and response through the current turn.": "\u8bb0\u5fc6\u9762\u677f\u8ddf\u8e2a\u9700\u6c42\u3001\u5f53\u524d\u5f71\u7247\u548c\u89c2\u4f17\u56de\u590d\u3002\u51b3\u7b56\u9762\u677f\u6309\u8f6e\u6b21\u5c55\u793a\u622a\u81f3\u5f53\u524d\u7684\u9009\u7247\u3001\u8ffd\u95ee\u548c\u56de\u5e94\u3002",
  "End of dialogue": "\u5bf9\u8bdd\u7ed3\u675f"
})

const patterns=[
  [/^(\d+) films$/, '$1 \u90e8\u5f71\u7247'],
  [/^Turn (\d+)$/, '\u7b2c $1 \u8f6e'],
  [/^(?:min|minutes?)$/, '\u5206\u949f'],
  [/^(≤\s*)?(\d+) min$/, '$1$2 \u5206\u949f'],
  [/^(\d+) turns?$/, '$1 \u8f6e'],
  [/^(\d+ \/ \d+) turns?$/, '$1 \u8f6e'],
  [/^Show (\d+) earlier turns?$/, '\u67e5\u770b\u6b64\u524d $1 \u8f6e'],
  [/^([\d,]+) results?$/, '\u5171 $1 \u6761\u7ed3\u679c'],
  [/^Initial rank #(\d+)$/, '\u521d\u59cb\u6392\u540d #$1'],
  [/^Recorded events through turn (\d+)\.$/, '\u622a\u81f3\u7b2c $1 \u8f6e\u7684\u4e8b\u4ef6\u3002'],
  [/^(Replay|Play|Pause) \(Space\)$/, (_,word)=>translate(word)+'\uff08\u7a7a\u683c\uff09'],
  [/^At T(\d+) the agent read “(.+)”\.$/, (_,num,active)=>'\u7b2c '+num+' \u8f6e\u63a8\u8350\u52a9\u624b\u7684\u89e3\u8bfb\u4e3a“'+translate(active)+'”\u3002'],
  [/^Candidates appear in initial rank order\. Missing details are marked unverified\. Current filter · (.+)\.$/,
    (_,filter)=>'\u5019\u9009\u5f71\u7247\u6309\u521d\u59cb\u6392\u540d\u6392\u5217\uff0c\u7f3a\u5931\u4fe1\u606f\u6807\u4e3a\u672a\u6838\u5b9e\u3002\u5f53\u524d\u7b5b\u9009\u6761\u4ef6\u4e3a'+translate(filter)+'\u3002'],
  [/^#(\d+) · (.+) · (\d+ min|Unknown)$/, (_,num,title,duration)=>'#'+num+' · '+title+' · '+translate(duration)]
]


// Some dynamic labels are compound conditions or summaries. Test the complete
// sentence before translating its parts. Unknown text passes through unchanged.
export function translate(text) {
  const key=text.trim()
  if(!key||!/[a-z]/i.test(key))return text
  let translated=Object.hasOwn(dictionary,key)?dictionary[key]:undefined
  if(translated===undefined) {
    for(const [match,replacement] of patterns) {
      if(!match.test(key))continue
      translated=key.replace(match,replacement)
      break
    }
  }
  if(translated===undefined) {
    const parts=key.split(/(\s+[·→+]\s+|(?:\s*\u00a0\s*)+)/)
    if(parts.length===1)return text
    translated=parts.map((part,i)=>i%2?part:translate(part)).join('')
  }
  return text.replace(key,()=>translated)
}

const preferenceKey='conrecdial.viewer.language'
export function preferredLanguage(storage) {
  try {return storage.getItem(preferenceKey)==='zh'?'zh':'en'}
  catch {return 'en'}
}

export function setupLanguage(onChange) {
  let storage
  try {storage=window.localStorage} catch { /* Session-only language. */ }
  let language=preferredLanguage(storage)
  const group=document.getElementById('languageSwitch')
  const originals=new WeakMap()
  const attrs=['title','aria-label','placeholder']
  const excluded='script,style,svg,pre,code,textarea,[translate="no"]'
  const watch={subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attrs}
  // Cache the source on the text or attribute node itself. Replaced DOM
  // fragments are collectible. Switching back never needs a reverse lookup.
  function localize(node) {
    const value=node.nodeValue
    const saved=originals.get(node)
    if(saved?.translated===value&&language==='zh')return
    if(language==='en') {
      if(saved?.translated===value)node.nodeValue=saved.source
      originals.delete(node)
      return
    }
    const translated=translate(value)
    if(translated!==value) {
      originals.set(node,{source:value,translated})
      node.nodeValue=translated
    } else originals.delete(node)
  }
  function update(node) {
    if(node.nodeType===Node.TEXT_NODE) {
      if(!node.parentElement?.closest(excluded))localize(node)
      return
    }
    if(node.nodeType!==Node.ELEMENT_NODE||node.closest(excluded))return
    for(const key of attrs) {
      const attribute=node.getAttributeNode(key)
      if(attribute)localize(attribute)
    }
    for(const child of node.childNodes)update(child)
  }
  const observer=new MutationObserver(changes=>{
    observer.disconnect()
    for(const change of changes) {
      if(change.type==='childList') {
        for(const child of change.addedNodes)update(child)
      } else if(change.type==='attributes') {
        const attr=change.target.getAttributeNode(change.attributeName)
        if(attr&&!change.target.closest(excluded))localize(attr)
      } else update(change.target)
    }
    observer.observe(document.documentElement,watch)
  })
  function apply() {
    observer.disconnect()
    document.documentElement.lang=language==='zh'?'zh-CN':'en'
    for(const button of group.querySelectorAll('button')) {
      button.setAttribute('aria-pressed',String(button.dataset.language===language))
    }
    update(document.documentElement)
    if(language==='zh')observer.observe(document.documentElement,watch)
  }
  group.addEventListener('click',event=>{
    const button=event.target.closest('button[data-language]')
    if(!button||button.dataset.language===language)return
    language=button.dataset.language
    try {storage.setItem(preferenceKey,language)} catch { /* Optional persistence. */ }
    apply()
    onChange?.()
  })
  apply()
}
