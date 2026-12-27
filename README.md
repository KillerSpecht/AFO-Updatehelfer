# AFO-Updatehelfer

A Windows utility for **AllForeverOne**, a non-commercial WoW Forever guild project. It checks selected addons for updates and stores compatible ZIPs outside the game directory. The guild addon itself, third-party packages and internal build tools are excluded from this repository.

## How it works

1. Import an original addon folder or add a CurseForge project ID and the addon's folder name.
2. Run a check manually or enable the optional daily Windows task. The helper queries project metadata and up to 50 recent files per project. It skips cached release IDs when the corresponding ZIP is still present.
3. For CurseForge, it checks the project's distribution flag, requires a download URL and checks the file hash against CurseForge metadata. The archive must contain a matching TOC for interface 16001.
4. Review the files locally. The helper only copies an addon's archive to a user-selected sync folder after explicit opt-in for that addon.

## Author permissions

The guild uses the staged files to prepare a private addon package. Check each author's license and permissions before enabling sharing or modifying an addon. API access alone does not grant redistribution rights. Keep attribution, project links and required license notices with permitted distributions. Support authors through their official project pages, including [Questie](https://www.curseforge.com/wow/addons/questie).

## Setup

Use Windows with Python 3.10+ and Tk. Download the source ZIP, extract it outside WoW and run `Start.cmd`. See the [German instructions](Anleitung.txt) for details.

For CurseForge checks, [apply for an API key](https://support.curseforge.com/support/solutions/articles/9000208346-about-the-curseforge-api-and-how-to-apply-for-a-key) and enter it in the local **API-Key** dialog. Never post keys in issues or commit them. The helper stores the key encrypted under the current Windows user account. Without a key, the default Questie entry uses the [official GitHub releases](https://github.com/Questie/Questie/releases). Local folder checks also work without a key.

**Testing status** — Local archive checks have been exercised with simulated API responses. Live CurseForge access and Windows scheduling still need end-to-end testing.
