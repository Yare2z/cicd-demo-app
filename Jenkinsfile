pipeline {
    agent any
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
    }
    parameters {
        string(name: 'REPO_URL', defaultValue: 'https://github.com/Yare2z/cicd-demo-app.git', description: 'HTTPS URL of your fork', trim: true)
        string(name: 'GIT_BRANCH', defaultValue: 'master', description: 'Existing branch to build', trim: true)
        booleanParam(name: 'RUN_TESTS', defaultValue: true, description: 'Run unit tests')
    }
    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                script {
                    if (!params.REPO_URL?.trim() || !params.GIT_BRANCH?.trim()) {
                        error('REPO_URL and GIT_BRANCH must not be empty')
                    }
                    checkout scmGit(
                        branches: [[name: "refs/heads/${params.GIT_BRANCH}"]],
                        userRemoteConfigs: [[url: params.REPO_URL]]
                    )
                    env.COMMIT_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    echo "Branch: ${params.GIT_BRANCH}"
                    echo "Commit SHA: ${env.COMMIT_SHA}"
                }
            }
        }
        stage('Validate') {
            steps {
                sh '''#!/bin/sh
set -eu
for file in README.md requirements.txt; do
    test -f "$file" || { echo "Missing required file: $file" >&2; exit 1; }
done
for directory in src tests; do
    test -d "$directory" || { echo "Missing required directory: $directory" >&2; exit 1; }
done
'''
            }
        }
        stage('Test') {
            when { expression { params.RUN_TESTS } }
            steps {
                sh 'python3 -m unittest discover -s tests -v'
            }
        }
        stage('Build') {
            steps {
                sh '''#!/bin/sh
set -eu
# Package tracked project files in a separate temporary directory.
staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT
git archive HEAD | tar -x -C "$staging"
printf 'BUILD_NUMBER=%s\nCOMMIT_SHA=%s\n' "$BUILD_NUMBER" "$COMMIT_SHA" > "$staging/build-info.txt"
tar -czf app.tar.gz -C "$staging" .
tar -tzf app.tar.gz
cat "$staging/build-info.txt"
'''
            }
        }
        stage('Archive') {
            steps {
                archiveArtifacts artifacts: 'app.tar.gz', fingerprint: true, onlyIfSuccessful: true
            }
        }
    }
    post {
        success { echo "SUCCESS: build #${env.BUILD_NUMBER}; artifact app.tar.gz is available." }
        failure { echo "FAILURE: build #${env.BUILD_NUMBER}; see the failing stage in Console Output." }
    }
}

