#!/usr/bin/env bash
set -Eeuo pipefail

REPO="apilpal/GEA"
OWNER="apilpal"
PROJECT_NUMBER=1
PROJECT_ID="PVT_kwHOABoVGc4Buw8q"

STATUS_FIELD="PVTSSF_lAHOABoVGc4Buw8qzhsz12w"
STATUS_TODO="f75ad846"
STATUS_PROGRESS="47fc9ee4"
STATUS_DONE="98236657"

usage() {
  cat <<'HELP'
GEA GitHub Management CLI

Read-only:
  tasks                  List open GitHub issues
  mine                   List your open issues
  team                   Open issue workload by assignee
  unassigned             List open, unassigned issues
  progress               Open issue counts by Project status
  summary                Show task, workload and audit totals
  epics                  List Epics and target dates
  show ISSUE             Display issue details
  prs                    List open pull requests
  checks PR              Display pull request CI checks
  sync                   Refresh and validate Project data
  audit                  Find GitHub/Project status mismatches

GitHub modifications:
  start ISSUE            Set Project status to In Progress
  done ISSUE             Set Project status to Done
  todo ISSUE             Set Project status to Todo
  assign ISSUE USER      Assign a GitHub issue

Examples:
  ./scripts/gea.sh tasks
  ./scripts/gea.sh progress
  ./scripts/gea.sh audit
  ./scripts/gea.sh start 114
  ./scripts/gea.sh assign 72 apilpal

Status changes affect only the Project field, not GitHub issue state.
Closed issues cannot be moved to Todo or In Progress.
HELP
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    printf 'Missing required command: %s\n' "$1" >&2
    exit 1
  }
}

valid_issue() {
  [[ "${1:-}" =~ ^[0-9]+$ ]] || {
    echo "Provide a numeric issue number." >&2
    exit 2
  }
}

project_items() {
  gh project item-list "$PROJECT_NUMBER" \
    --owner "$OWNER" --limit 200 --format json
}

all_issues() {
  gh issue list --repo "$REPO" --state all --limit 200 \
    --json number,title,state,assignees,url
}

open_issues() {
  gh issue list --repo "$REPO" --state open --limit 200 \
    --json number,title,state,assignees,url
}

joined_open_tasks() {
  jq -n \
    --slurpfile project <(project_items) \
    --slurpfile issues <(open_issues) '
      ($project[0].items // $project[0]) as $items
      | [
          $issues[0][]
          | select((.title | startswith("Epic ")) | not)
          | . as $issue
          | . + {
              projectStatus: (
                [
                  $items[]
                  | select(
                      .content.type? == "Issue"
                      and .content.number == $issue.number
                    )
                  | .status
                ][0] // "Not in Project"
              )
            }
        ]
    '
}

list_open_items() {
  local filter="$1"
  local user="${2:-}"

  joined_open_tasks |
    jq -r --arg filter "$filter" --arg user "$user" '
      (["ISSUE", "STATUS", "ASSIGNEE", "TITLE"] | @tsv),
      (
        .[]
        | select(
            if $filter == "mine" then
              any(.assignees[]?; .login == $user)
            elif $filter == "unassigned" then
              ((.assignees // []) | length == 0)
            else true end
          )
        | [
            .number,
            .projectStatus,
            (
              [.assignees[]?.login] | join(",")
              | if . == "" then "unassigned" else . end
            ),
            .title
          ]
        | @tsv
      )
    '
}

set_status() {
  local issue="$1"
  local label="$2"
  local option="$3"
  local expected="$4"
  local state items item_id actual

  valid_issue "$issue"

  state="$(gh issue view "$issue" --repo "$REPO" --json state --jq .state)"

  if [[ "$state" == "CLOSED" && "$expected" != "Done" ]]; then
    echo "Refusing: GitHub issue #$issue is CLOSED." >&2
    echo "A closed issue cannot be moved to $expected." >&2
    exit 1
  fi

  items="$(project_items)"
  item_id="$(jq -r --argjson n "$issue" '
    (.items // .)[]
    | select(.content.type? == "Issue" and .content.number? == $n)
    | .id
  ' <<< "$items")"

  [[ -n "$item_id" ]] || {
    echo "Issue #$issue is not in Project #$PROJECT_NUMBER." >&2
    exit 1
  }

  gh project item-edit \
    --project-id "$PROJECT_ID" \
    --id "$item_id" \
    --field-id "$STATUS_FIELD" \
    --single-select-option-id "$option"

  actual="$(project_items | jq -r --argjson n "$issue" '
    (.items // .)[]
    | select(.content.type? == "Issue" and .content.number? == $n)
    | .status
  ' | head -n 1)"

  [[ "$actual" == "$expected" ]] || {
    printf 'Verification failed: expected %s, got %s\n' \
      "$expected" "${actual:-missing}" >&2
    exit 1
  }

  printf 'Verified: #%s -> %s (Project status only)\n' "$issue" "$label"
}


summary_report() {
  local tasks closed_count mismatch_count
  tasks="$(joined_open_tasks)"

  closed_count="$(
    gh issue list --repo "$REPO" --state closed --limit 200 \
      --json number,title |
      jq '[.[] | select((.title | startswith("Epic ")) | not)] | length'
  )"

  mismatch_count="$(
    jq -n \
      --slurpfile project <(project_items) \
      --slurpfile issues <(all_issues) '
        ($project[0].items // $project[0]) as $items
        | [
            $items[]
            | select(.content.type? == "Issue")
            | . as $item
            | ($issues[0][] |
                select(.number == $item.content.number)) as $issue
            | select(
                ($issue.state == "CLOSED" and $item.status != "Done")
                or
                ($issue.state == "OPEN" and $item.status == "Done")
              )
          ]
        | length
      '
  )"

  echo "=== GEA TASK SUMMARY ==="
  printf '%s\n' "$tasks" | jq -r '
    "Open tasks: \(length)",
    "  Todo: \([.[] | select(.projectStatus == "Todo")] | length)",
    "  In Progress: \([.[] | select(.projectStatus == "In Progress")] | length)",
    "  Done in Project but open on GitHub: \([.[] | select(.projectStatus == "Done")] | length)",
    "  Not in Project: \([.[] | select(.projectStatus == "Not in Project")] | length)",
    "Unassigned: \([.[] | select((.assignees // []) | length == 0)] | length)"
  '

  echo
  echo "=== OPEN ASSIGNEE WORKLOAD ==="
  printf '%s\n' "$tasks" | jq -r '
    [.[] | .assignees[]?.login]
    | group_by(.)
    | map({user: .[0], count: length})
    | sort_by(-.count)[]
    | "\(.user): \(.count)"
  '

  printf 'Closed historical tasks: %s\n' "$closed_count"
  printf 'GitHub/Project status mismatches: %s\n' "$mismatch_count"
}

main() {
  need_cmd gh
  need_cmd jq

  local cmd="${1:-help}"

  case "$cmd" in
    help|-h|--help)
      usage
      ;;

    tasks)
      list_open_items "all"
      ;;

    mine)
      me="$(gh api user --jq .login)"
      list_open_items "mine" "$me"
      ;;

    unassigned)
      list_open_items "unassigned"
      ;;

    team)
      joined_open_tasks |
        jq -r '
          [
            .[] | .assignees[]?.login
          ]
          | group_by(.)
          | map({user: .[0], count: length})
          | sort_by(-.count)[]
          | "\(.user): \(.count) open tasks"
        '

      unassigned_count="$(
        joined_open_tasks |
          jq '[.[] | select((.assignees // []) | length == 0)] | length'
      )"
      printf 'unassigned: %s open tasks\n' "$unassigned_count"
      ;;

    progress)
      echo "=== OPEN TASKS BY PROJECT STATUS ==="
      joined_open_tasks |
        jq -r '
          group_by(.projectStatus)
          | map({
              status: .[0].projectStatus,
              count: length
            })[]
          | "\(.status): \(.count)"
        '

      closed_count="$(
        gh issue list --repo "$REPO" --state closed --limit 200 \
          --json number,title |
          jq '[.[] | select((.title | startswith("Epic ")) | not)] | length'
      )"
      printf "Closed GitHub tasks (historical): %s\n" "$closed_count"
      ;;

    summary)
      summary_report
      ;;

    epics)
      project_items |
        jq -r '
          (.items // .)[]
          | select(.content.type? == "Issue"
              and (.title | startswith("Epic ")))
          | [
              .content.number,
              (.status // "No status"),
              (."target Date" // "not set"),
              .title
            ]
          | @tsv
        ' |
        awk -F '\t' '
          BEGIN {
            printf "%-7s %-14s %-12s %s\n",
              "ISSUE", "STATUS", "TARGET", "EPIC"
          }
          {
            printf "%-7s %-14s %-12s %s\n",
              $1, $2, $3, $4
          }'
      ;;

    show)
      valid_issue "${2:-}"
      gh issue view "$2" --repo "$REPO"
      ;;

    start)
      set_status "${2:-}" "In Progress" "$STATUS_PROGRESS" "In Progress"
      ;;

    done)
      set_status "${2:-}" "Done" "$STATUS_DONE" "Done"
      ;;

    todo)
      set_status "${2:-}" "Todo" "$STATUS_TODO" "Todo"
      ;;

    assign)
      valid_issue "${2:-}"
      [[ -n "${3:-}" ]] || {
        echo "Usage: gea.sh assign ISSUE USER" >&2
        exit 2
      }
      gh issue edit "$2" --repo "$REPO" --add-assignee "$3"
      gh issue view "$2" --repo "$REPO" \
        --json number,assignees \
        --jq '"Verified #\(.number): " + ([.assignees[].login] | join(", "))'
      ;;

    prs)
      gh pr list --repo "$REPO" --state open --limit 100
      ;;

    checks)
      valid_issue "${2:-}"
      gh pr checks "$2" --repo "$REPO"
      ;;

    audit)
      project="$(project_items)"
      issues="$(all_issues)"

      jq -r --argjson issues "$issues" '
        [
          (.items // .)[]
          | select(.content.type? == "Issue")
          | . as $item
          | ($issues[] | select(.number == $item.content.number)) as $issue
          | select(
              ($issue.state == "CLOSED" and $item.status != "Done")
              or
              ($issue.state == "OPEN" and $item.status == "Done")
            )
          | [
              $item.content.number,
              $issue.state,
              ($item.status // "No status"),
              $item.title
            ]
        ][]
        | @tsv
      ' <<< "$project" |
      awk -F '\t' '
        BEGIN {
          printf "%-7s %-10s %-14s %s\n",
            "ISSUE", "GH STATE", "PROJECT", "TITLE"
        }
        {
          printf "%-7s %-10s %-14s %s\n",
            $1, $2, $3, $4
        }'
      ;;

    sync)
      data="$(project_items)"
      jq -e '(.items // .) | type == "array"' >/dev/null <<< "$data"
      count="$(jq '(.items // .) | length' <<< "$data")"
      printf 'Project data refreshed. Items returned: %s (limit 200).\n' "$count"
      ;;

    *)
      echo "Unknown command: $cmd" >&2
      usage >&2
      exit 2
      ;;
  esac
}

main "$@"
