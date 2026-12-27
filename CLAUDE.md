# Agent Guidelines

Follow [CONTRIBUTING.md](./CONTRIBUTING.md) for all contribution conventions.

## Git and pull requests

- Follow [Before you push or post](CONTRIBUTING.md#before-you-push-or-post). Check each outgoing
  commit and patch, including skill examples, code comments and eval fixtures. Check PR text,
  review replies, media and linked artifacts for customer PII, credentials, workspace identifiers
  and sensitive internal service details.
- Follow the [commit and PR conventions](CONTRIBUTING.md#commits-and-pull-requests). Use
  Conventional Commits for commits and PR titles. Keep one concern per PR and make review fixes
  in new commits.
- Use the [PR template](.github/pull_request_template.md). Remove unused headings and comments.
  Explain the problem, change and verification in plain bullets. Include before-and-after eval
  results when changing skill rules. Omit agent conversations and private issue details.
  Update the body when the diff changes and end it with the model and coding tool used.
- Review the final squash message before merging. It defaults to the PR title and body.
