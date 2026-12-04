pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 15, unit: 'MINUTES')
    }

    parameters {
        string(name: 'REPO_URL', defaultValue: 'https://github.com/Yare2z/cicd-demo-app.git', description: 'HTTPS URL of the fork', trim: true)
        string(name: 'GIT_BRANCH', defaultValue: 'master', description: 'Branch to build', trim: true)
        booleanParam(name: 'RUN_TESTS', defaultValue: true, description: 'Run unittest and generate coverage.xml')
        booleanParam(name: 'DEPLOY', defaultValue: false, description: 'Deploy the built image locally after tests')
        string(name: 'APP_PORT', defaultValue: '18080', description: 'Local port from 1024 to 65535', trim: true)
    }

    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                script {
                    if (!params.REPO_URL?.trim() || !params.GIT_BRANCH?.trim()) {
                        echo 'Checkout skipped: Validate will reject empty REPO_URL or GIT_BRANCH'
                        return
                    }
                    checkout scmGit(
                        branches: [[name: "refs/heads/${params.GIT_BRANCH}"]],
                        userRemoteConfigs: [[url: params.REPO_URL]]
                    )
                    env.COMMIT_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    env.SHORT_SHA = sh(script: 'git rev-parse --short=8 HEAD', returnStdout: true).trim()
                    echo "COMMIT_SHA=${env.COMMIT_SHA} GIT_BRANCH=${params.GIT_BRANCH} BUILD_NUMBER=${env.BUILD_NUMBER}"
                }
            }
        }

        stage('Validate') {
            steps {
                script {
                    if (!params.REPO_URL?.trim() || !params.GIT_BRANCH?.trim()) {
                        error('Validate: REPO_URL and GIT_BRANCH must not be empty')
                    }
                    def port = params.APP_PORT?.trim()
                    if (!(port ==~ /[0-9]{1,5}/) || port.toInteger() < 1024 || port.toInteger() > 65535) {
                        error('Validate: APP_PORT must be an integer from 1024 to 65535')
                    }
                    env.DEPLOY_PORT = port.toInteger().toString()
                    if (params.DEPLOY && !params.RUN_TESTS) {
                        error('Validate: DEPLOY=true requires RUN_TESTS=true')
                    }
                }
                sh '''set -eu
                    for file in README.md requirements.txt .flake8 .dockerignore Dockerfile Jenkinsfile ansible/deploy.yml src/calculator.py src/http_app.py tests/test_calculator.py tests/test_http_app.py; do
                        if [ ! -f "$file" ]; then
                            echo "Validate: missing required file $file" >&2
                            exit 1
                        fi
                    done
                '''
            }
        }

        stage('Lint') {
            steps {
                sh '''set -eu
                    rc=0
                    python3 -m flake8 src tests >lint.txt 2>&1 || rc=$?
                    cat lint.txt
                    if [ "$rc" -ne 0 ]; then
                        echo "Lint: flake8 failed (exit $rc)" >&2
                        exit "$rc"
                    fi
                    echo 'Lint: flake8 passed' | tee -a lint.txt
                '''
            }
        }

        stage('Test') {
            when { expression { params.RUN_TESTS } }
            steps {
                sh '''set -eu
                    rc=0
                    python3 -m coverage run -m unittest discover -s tests -v >tests.txt 2>&1 || rc=$?
                    cat tests.txt
                    report_rc=0
                    if [ -f .coverage ] || [ "$rc" -eq 0 ]; then
                        python3 -m coverage xml -o coverage.xml || report_rc=$?
                    fi
                    if [ "$report_rc" -ne 0 ]; then
                        echo "Test: coverage XML generation failed (exit $report_rc)" >&2
                    fi
                    if [ "$rc" -ne 0 ]; then
                        echo "Test: unittest failed (exit $rc)" >&2
                        exit "$rc"
                    fi
                    exit "$report_rc"
                '''
            }
        }

        stage('Build Image') {
            steps {
                script {
                    env.APP_IMAGE = "student-app:${env.BUILD_NUMBER}-${env.SHORT_SHA}"
                }
                sh '''set -eu
                    docker build --tag "$APP_IMAGE" .
                    printf 'COMMIT_SHA=%s\\nGIT_BRANCH=%s\\nBUILD_NUMBER=%s\\nIMAGE=%s\\n' \
                        "$COMMIT_SHA" "$GIT_BRANCH" "$BUILD_NUMBER" "$APP_IMAGE" >build-info.txt
                    cat build-info.txt
                '''
            }
        }

        stage('Deploy') {
            when { expression { params.DEPLOY } }
            steps {
                sh '''set -eu
                    ansible-playbook -i localhost, --syntax-check ansible/deploy.yml
                    ansible-playbook -i localhost, ansible/deploy.yml -e "app_image=$APP_IMAGE" -e "app_port=$DEPLOY_PORT"
                '''
            }
        }

        stage('Verify') {
            when { expression { params.DEPLOY } }
            steps {
                sh '''set -eu
                    status=$(curl --fail --silent --show-error --noproxy '*' --max-time 10 \
                        --write-out '%{http_code}' "http://127.0.0.1:$DEPLOY_PORT/health" -o health.json)
                    printf 'Verify: HTTP %s\\n' "$status"
                    test "$status" = 200
                    cat health.json
                    printf '\\n'
                    python3 -c 'import json; data = json.load(open("health.json")); assert data.get("status") == "ok", data'
                '''
            }
        }
    }

    post {
        always {
            echo "RESULT=${currentBuild.currentResult} BUILD_NUMBER=${env.BUILD_NUMBER}"
            archiveArtifacts artifacts: 'build-info.txt,coverage.xml,lint.txt,tests.txt,health.json', allowEmptyArchive: true, fingerprint: true
        }
    }
}
