# DuelingBook replays

DuelingBook can ask for a human check before it shows a replay, so the player gets the data and the agent does the rest. The agent never clicks that check. No login is needed. The data has every logged move with its second, the chat, and the hands of both players.

## Get the data
**With a bookmark.** Create a bookmark with this as its address. It has no spaces on purpose: copying from a terminal can swallow them, and Chrome does not report broken bookmarks. Agents put it into the clipboard with `grep '^javascript:' docs/replays.md | tr -d '\n' | pbcopy`.

```
javascript:((n,a)=>{try{n=typeof(replay_arr)=='undefined'?[]:[...new(Set)([...previous_plays,...replay_arr])];if(!n.length){alert('No\u0020replay\u0020loaded\u0020yet.\u0020Wait\u0020until\u0020it\u0020starts,\u0020then\u0020click\u0020again.');return}a=document.createElement('a');a.href=URL.createObjectURL(new(Blob)([JSON.stringify({id:duelId,player1:{username:player1.username},player2:{username:player2.username},plays:n})],{type:'application/json'}));a.download='duelingbook-'+duelId+'.json';document.body.append(a);a.click();a.remove()}catch(e){alert('Bookmark\u0020error:\u0020'+e)}})()
```

Open the replay, do the human check if one appears, and click the bookmark once the replay has started. The data lands in the Downloads folder. Click before you fast-forward or skip a game: fast-forward loses chat lines, and skipping loses the moves of that game. Reloading the page brings everything back.

**Without the bookmark.** Open the developer tools on the Network tab, load the replay, filter for `view-replay`, right-click it, Copy, Copy response.

## Commands
| Command | |
|---|---|
| `./lab db save [file]` | from the file, a new bookmark download, or the clipboard. Prints games, winners and a self-check |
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
6. Mark the decision with `scene` and `note`, and use `./lab scene` for the real game and the better line, so nobody has to watch the whole combo again.
7. For "should I have used Ash here?", let `./lab score` compare every choice. The score is a draft: say so, and give the reason for the better play too. See `docs/score.md`.

The engine knows some cards under older names. `draft` already writes the engine's names.
