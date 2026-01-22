#!/bin/bash

echo "🚀 Setting up GitHub repository for Secure Lab Report System"
echo

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo "❌ Git is not installed"
    echo "Please install Git from https://git-scm.com/"
    exit 1
fi

echo "✅ Git is installed"
echo

# Initialize git repository if not already initialized
if [ ! -d ".git" ]; then
    echo "📁 Initializing Git repository..."
    git init
    echo "✅ Git repository initialized"
else
    echo "✅ Git repository already exists"
fi

echo

# Check if .gitignore exists
if [ ! -f ".gitignore" ]; then
    echo "❌ .gitignore file not found"
    echo "Please make sure .gitignore file exists"
    exit 1
fi

echo "✅ .gitignore file found"
echo

# Add all files
echo "📦 Adding files to Git..."
git add .

# Check git status
echo
echo "📋 Git Status:"
git status --short

echo
echo "💡 Next steps:"
echo "1. Review the files above that will be committed"
echo "2. Run: git commit -m \"Initial commit: Secure Lab Report System\""
echo "3. Create a repository on GitHub.com"
echo "4. Run: git remote add origin https://github.com/yourusername/your-repo-name.git"
echo "5. Run: git push -u origin main"
echo
echo "📖 For detailed instructions, see GITHUB_SETUP_GUIDE.md"
echo

read -p "Press Enter to continue..."