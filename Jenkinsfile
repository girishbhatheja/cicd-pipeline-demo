// Build → test → scan → push → GitOps deploy.
// Argo CD (k8s-platform-gitops) watches helm/sample-app and rolls out the new tag.
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    environment {
        IMAGE = 'ghcr.io/girishbhatheja/sample-app'
        TRIVY_VERSION = '0.77.0'
    }

    stages {
        stage('Prepare') {
            steps {
                script {
                    env.TAG = sh(returnStdout: true, script: 'git rev-parse --short HEAD').trim()
                    def msg = sh(returnStdout: true, script: 'git log -1 --pretty=%B').trim()
                    // The deploy stage commits back to this repo - don't build our own commit again
                    env.SKIP = msg.contains('[skip ci]') ? 'true' : 'false'
                    currentBuild.displayName = "#${env.BUILD_NUMBER} ${env.TAG}"
                }
            }
        }

        stage('Lint & unit tests') {
            when { expression { env.SKIP == 'false' } }
            agent {
                docker {
                    image 'python:3.13-slim'
                    reuseNode true
                }
            }
            environment { HOME = "${env.WORKSPACE}" }
            steps {
                sh '''
                    python -m venv .venv
                    .venv/bin/pip install --no-cache-dir -q -r requirements-dev.txt
                    .venv/bin/ruff check .
                    mkdir -p reports
                    .venv/bin/pytest --cov=app --cov-report=term --junitxml=reports/junit.xml
                '''
            }
            post {
                always { junit 'reports/junit.xml' }
            }
        }

        stage('Build image') {
            when { expression { env.SKIP == 'false' } }
            steps {
                sh 'docker build --pull --build-arg APP_VERSION=$TAG -t $IMAGE:$TAG .'
            }
        }

        stage('Security scan (Trivy)') {
            when { expression { env.SKIP == 'false' } }
            steps {
                // Fail the build on CRITICAL vulnerabilities that already have a fix available
                sh '''
                    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
                      aquasec/trivy:$TRIVY_VERSION image \
                      --exit-code 1 --severity CRITICAL --ignore-unfixed --no-progress \
                      $IMAGE:$TAG
                '''
            }
        }

        stage('Push image') {
            when { expression { env.SKIP == 'false' && env.GIT_BRANCH ==~ /(origin\/)?main/ } }
            steps {
                withCredentials([usernamePassword(credentialsId: 'ghcr', usernameVariable: 'REG_USER', passwordVariable: 'REG_TOKEN')]) {
                    sh '''
                        echo "$REG_TOKEN" | docker login ghcr.io -u "$REG_USER" --password-stdin
                        docker push $IMAGE:$TAG
                        docker logout ghcr.io
                    '''
                }
            }
        }

        stage('Deploy via GitOps') {
            when { expression { env.SKIP == 'false' && env.GIT_BRANCH ==~ /(origin\/)?main/ } }
            steps {
                withCredentials([gitUsernamePassword(credentialsId: 'github', gitToolName: 'Default')]) {
                    sh '''
                        git config user.name  "jenkins-bot"
                        git config user.email "jenkins-bot@users.noreply.github.com"
                        git checkout -B main origin/main
                        sed -i "s/^  tag: .*/  tag: \\"$TAG\\"/" helm/sample-app/values.yaml
                        git add helm/sample-app/values.yaml
                        git commit -m "deploy: sample-app $TAG [skip ci]" || echo "Tag already deployed"
                        git push origin main
                    '''
                }
            }
        }
    }

    post {
        always {
            sh 'docker image rm $IMAGE:$TAG 2>/dev/null || true'
        }
        success { echo "Deployed ${env.IMAGE}:${env.TAG}. Argo CD will sync it within ~3 minutes." }
        failure { echo 'Pipeline failed - check the stage logs above.' }
    }
}
