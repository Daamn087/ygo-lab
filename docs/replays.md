# DuelingBook replays

DuelingBook asks for a human check before it shows a replay, so the player gets the data and the agent does the rest. The agent never clicks that check. No login is needed. The data has every logged move with its second, the chat, and the hands of both players.

## Get the data
**With a bookmark (once set up, two clicks).** Create a bookmark with this as its address:

```
javascript:(()=>{if(typeof loadReplayComplete!='function')return alert('Open a DuelingBook replay first');if(replay_loaded)return alert('Reload the page and click this before the human check');const f=loadReplayComplete;loadReplayComplete=s=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([s],{type:'application/json'}));a.download='duelingbook-'+new URLSearchParams(location.search).get('id')+'.json';a.click();return f(s)};alert('Ready. Now do the human check.')})()
```

Open the replay, click the bookmark, do the human check. The data lands in the Downloads folder.

**Without the bookmark.** Open the developer tools on the Network tab before the check, do the check, filter for `view-replay`, right-click it, Copy, Copy response.

## Commands
| Command | |
|---|---|
| `./lab db save [file]` | from the file, the clipboard, or the newest bookmark download. Prints games, winners and a self-check |
| `./lab db show 88275272 4 --as Name` | game 4 as a timeline with boards, with only what that player could know |
| `… --until 2032` | stop at this second and show the board, for one decision |
| `… --open` | both hands and all Set cards |
| `./lab db draft 88275272 4` | first version of a `.line` file with the real hands and draws |

Replays stay in `data/replays/`. They have other people's names and chat in them, so never commit them.

## What the log cannot tell
- DuelingBook is manual. The log says which card was moved, not which effect resolved. Targets, chain order and "I decline" are often missing or only in the chat.
- Takebacks, misclicks and cards shown for fun look like real moves. The chat usually explains them.
- Only cards that showed up are known, not the full lists.
- The self-check compares the board with the hand sizes in the log. If it reports places that do not fit, clear those up first.

## Review a game
1. `show --as` first, and judge each decision from that. Only then `--open`. Say which part is hindsight.
2. Ask the player about unclear spots in one go, and only about those: missing targets, unusual order, long pauses.
3. Read the texts of all cards involved, also the ones that Summoned a monster: "unaffected" is often written on the other card.
4. `draft` the line and correct it until it reproduces the game. `# ?` marks steps that need a look. A stop shows what would be legal.
5. Test the alternative as a copy of that line, against the opponent's **best** answer, not only the one from the game. A line that only stops the kill is not yet a good line.
6. Offer EDOPro replays of the real game and the better line.

The engine knows some cards under older names. `draft` already writes the engine's names.
