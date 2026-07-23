# 🐚 PyShell: An Advanced Custom Unix-style Shell

![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-lightgrey.svg)

A feature-rich, fully functional command-line interpreter built entirely from scratch in Python. 

This project goes beyond a basic REPL, implementing advanced shell concepts like process pipelines, background job management, robust tab-completion, and command history persistence. It was built to deeply explore operating system concepts, POSIX system calls, and shell environment management.

## ✨ Features

### Core Execution & Navigation
* **Custom REPL Loop:** Handles continuous user input with a dynamic prompt.
* **Process Execution:** Spawns child processes to execute external system commands using system-level forks and execution (`execvp`).
* **Directory Navigation:** Native support for the `cd` and `pwd` built-in commands to navigate and track the current working directory.

### Advanced I/O & Execution Flow
* **Pipelines (`|`):** Connect multiple commands together, piping the standard output of one command directly into the standard input of the next.
* **Redirection (`>`, `<`):** Redirect the output of a command to a file, or read input from a file instead of standard input.
* **Background Jobs (`&`):** Launch and manage background jobs, allowing you to run multiple commands concurrently without blocking the main shell.

### Shell Syntax & Environment
* **Parameter Expansion:** Full support for shell variables. Store values and reference them in commands using `$VAR` or `${VAR}`.
* **Quoting:** Supports single and double quotes to preserve whitespace and special characters in command arguments.

### History & Autocompletion
* **Interactive History:** Use the UP and DOWN arrow keys to scroll through previously entered commands, or view them all using the `history` builtin.
* **History Persistence:** Automatically saves and loads your command history to and from a local file across shell sessions.
* **Intelligent Tab Completion:**
  * **Command Completion:** Autocompletes built-in commands and executable files in your `$PATH`.
  * **Filename Completion:** Autocompletes file and directory paths based on your current working directory.
  * **Programmable Completion:** Supports the `complete` builtin and external completer scripts (`-C`), allowing custom tab-completion behavior for specific commands.

## 🚀 Getting Started

### Prerequisites
This project relies on Python's standard library. A Unix-like operating system (Linux, macOS) is required for full POSIX system call compatibility.
* Python 3.8+

### Installation

1. Clone the repository:
   ```bash
   git clone [https://github.com/](https://github.com/)<YOUR-USERNAME>/<YOUR-REPO-NAME>.git
