.DEFAULT_GOAL := help

DOTFILES      := $(HOME)/dotfiles
CURSOR_SKILLS := $(HOME)/.cursor/skills-cursor
CLAUDE_SKILLS := $(HOME)/.claude/skills
AGENTS_SKILLS := $(HOME)/.agents/skills
SKILLS        := $(notdir $(patsubst %/,%,$(dir $(wildcard $(DOTFILES)/skills/*/SKILL.md))))
# ~/.skills.local holds private, machine-specific skills that are never tracked in git.
LOCAL_SKILLS_DIR := $(HOME)/.skills.local
LOCAL_SKILLS     := $(notdir $(patsubst %/,%,$(dir $(wildcard $(LOCAL_SKILLS_DIR)/*/SKILL.md))))

.PHONY: help slink slink-skills slink-skills-cursor slink-skills-claude slink-skills-agents slink-zsh slink-vim \
        zip-skills claude-plugin claude-plugin-version claude-plugin-release hooks \
        install install-brew install-npm \
        backup backup-brew backup-apps backup-npm

help: ## List available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-24s\033[0m %s\n", $$1, $$2}' | \
		sort

## Symlinks

slink: slink-skills slink-zsh slink-vim ## Symlink all dotfiles configs

slink-skills: slink-skills-cursor slink-skills-claude slink-skills-agents ## Symlink skills into Cursor, Claude, and Agents

slink-skills-cursor: ## Symlink skills into ~/.cursor/skills-cursor
	@mkdir -p $(CURSOR_SKILLS)
	@echo "Cursor"
	@for s in $(SKILLS); do \
		rm -rf "$(CURSOR_SKILLS)/$$s"; \
		ln -s "$(DOTFILES)/skills/$$s" "$(CURSOR_SKILLS)/$$s"; \
		echo "  linked $$s"; \
	done
	@for s in $(LOCAL_SKILLS); do \
		rm -rf "$(CURSOR_SKILLS)/$$s"; \
		ln -s "$(LOCAL_SKILLS_DIR)/$$s" "$(CURSOR_SKILLS)/$$s"; \
		echo "  linked $$s (local)"; \
	done

slink-skills-claude: ## Symlink skills into ~/.claude/skills
	@mkdir -p $(CLAUDE_SKILLS)
	@echo "Claude"
	@for s in $(SKILLS); do \
		rm -rf "$(CLAUDE_SKILLS)/$$s"; \
		ln -s "$(DOTFILES)/skills/$$s" "$(CLAUDE_SKILLS)/$$s"; \
		echo "  linked $$s"; \
	done
	@for s in $(LOCAL_SKILLS); do \
		rm -rf "$(CLAUDE_SKILLS)/$$s"; \
		ln -s "$(LOCAL_SKILLS_DIR)/$$s" "$(CLAUDE_SKILLS)/$$s"; \
		echo "  linked $$s (local)"; \
	done

slink-skills-agents: ## Symlink skills into ~/.agents/skills
	@mkdir -p $(AGENTS_SKILLS)
	@echo "Agents"
	@for s in $(SKILLS); do \
		rm -rf "$(AGENTS_SKILLS)/$$s"; \
		ln -s "$(DOTFILES)/skills/$$s" "$(AGENTS_SKILLS)/$$s"; \
		echo "  linked $$s"; \
	done
	@for s in $(LOCAL_SKILLS); do \
		rm -rf "$(AGENTS_SKILLS)/$$s"; \
		ln -s "$(LOCAL_SKILLS_DIR)/$$s" "$(AGENTS_SKILLS)/$$s"; \
		echo "  linked $$s (local)"; \
	done

slink-zsh: ## Symlink ~/.zshrc and ~/.zprofile
	@ln -sfn $(DOTFILES)/zsh/.zshrc ~/.zshrc
	@ln -sfn $(DOTFILES)/zsh/.zprofile ~/.zprofile
	@echo "linked ~/.zshrc and ~/.zprofile"

slink-vim: ## Symlink ~/.vimrc and solarized colors
	@ln -sfn $(DOTFILES)/vim/.vimrc ~/.vimrc
	@mkdir -p ~/.vim/colors
	@ln -sfn $(DOTFILES)/vim/vim-colors-solarized/colors/solarized.vim ~/.vim/colors/solarized.vim
	@echo "linked ~/.vimrc and solarized colors"

## Package

# Lists files through git so gitignored data (.review-harvest, .DS_Store) never ships.
zip-skills: ## Zip each skill into skills/<name>.zip for uploading to Claude
	@for s in $(SKILLS); do \
		rm -f "$(DOTFILES)/skills/$$s.zip"; \
		(cd "$(DOTFILES)/skills" && git ls-files -co --exclude-standard "$$s" | \
			while IFS= read -r f; do [ -e "$$f" ] && echo "$$f"; done | zip -q "$$s.zip" -@) || exit 1; \
		echo "  zipped $$s"; \
	done

claude-plugin: ## Pack skills/claude-plugin-skills.yaml into dist/<name>-<version>.zip
	@$(DOTFILES)/scripts/claude-plugin.sh build

claude-plugin-version: ## Show the next Claude plugin version and what changed
	@$(DOTFILES)/scripts/claude-plugin.sh version

claude-plugin-release: ## Publish the Claude plugin zip as a GitHub release (CI runs it on main)
	@$(DOTFILES)/scripts/claude-plugin.sh release

## Git

# The email comes from the signed-in gh account, so no address is written in this repo.
hooks: ## Use .githooks and a GitHub noreply email in this repo
	@git -C $(DOTFILES) config core.hooksPath .githooks
	@echo "core.hooksPath = .githooks"
	@email=$$(git -C $(DOTFILES) config --local user.email); \
	case "$$email" in \
		*@users.noreply.github.com) ;; \
		*) email=$$(gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"') || { \
			echo "Could not read the GitHub account. Run 'gh auth login', then 'make hooks' again." >&2; exit 1; }; \
		   git -C $(DOTFILES) config user.email "$$email" ;; \
	esac; \
	echo "user.email = $$email"

## Install

install: install-brew install-npm ## Install brew and npm packages from backups

install-brew: ## Install brew packages from brew/packages
	@cat $(DOTFILES)/brew/packages | xargs brew install

install-npm: ## Install global npm packages
	@npm install -g public-ip-cli internal-ip-cli trash-cli vercel serve

## Backup

backup: backup-brew backup-apps backup-npm ## Regenerate all backup files

backup-brew: ## Update brew/packages via interactive script
	@$(DOTFILES)/brew/update-brew-packages.sh

backup-apps: ## Update apps/installed-apps.json via interactive script
	@$(DOTFILES)/apps/update-installed-apps.sh

backup-npm: ## Print global npm packages (for manual backup)
	@npm list -g --depth 0
