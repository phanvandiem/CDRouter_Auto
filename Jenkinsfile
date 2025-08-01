pipeline {
    agent any

    options {
        timeout(time: 100, unit: 'HOURS')
        disableConcurrentBuilds()
        timestamps()
    }

    parameters {
        string(name: 'BRANCH', defaultValue: 'develop', description: 'Branch to build')
    }

    environment {
        REPO_URL = 'https://bitbucket.dasanns.com/scm/ats/cdrouter-automation.git'
        CREDENTIALS_ID = 'bitbucket' // your Jenkins credentials ID
        VENV_PATH = '/home/jenkins/.venv' // adjust as needed
        ENV_FILE_SOURCE = '/home/jenkins/.env' // adjust as needed
    }

    stages {
        stage('Check Changes Under run/') {
            steps {
                script {
                    def hasRelevantChanges = false

                    def prevCommit = env.GIT_PREVIOUS_SUCCESSFUL_COMMIT
                    def currCommit = env.GIT_COMMIT

                    if (!prevCommit || !currCommit) {
                        echo "No previous commit info available, proceeding with build by default."
                        hasRelevantChanges = true
                    } else {
                        def changes = sh(
                            script: "git diff --name-only ${prevCommit} ${currCommit}",
                            returnStdout: true
                        ).trim()

                        echo "Changed files:\n${changes}"

                        def changedFiles = changes ? changes.split('\n') : []
                        if (changedFiles.any { it.startsWith('run/') }) {
                            hasRelevantChanges = true
                            echo "✅ Relevant changes detected under 'run/'. Proceeding with pipeline."
                        } else {
                            echo "⚠️ No relevant changes under 'run/'. Skipping pipeline stages."
                        }
                    }

                    if (!hasRelevantChanges) {
                        currentBuild.result = 'SUCCESS'
                        error("No relevant changes detected. Skipping pipeline.")
                    }
                }
            }
        }

        stage('Cleanup Workspace') {
            steps {
                echo '🧹 Cleaning workspace...'
                cleanWs()
            }
        }

        stage('Clone Repository') {
            steps {
                echo "🔄 Cloning branch '${params.BRANCH}' from ${REPO_URL}..."
                checkout([
                    $class: 'GitSCM',
                    branches: [[name: "${params.BRANCH}"]],
                    userRemoteConfigs: [[
                        url: "${REPO_URL}",
                        credentialsId: "${CREDENTIALS_ID}"
                    ]]
                ])
            }
        }

        stage('Copy .env Configuration') {
            steps {
                echo '📋 Copying .env file into workspace...'
                sh "cp ${ENV_FILE_SOURCE} ${WORKSPACE}/.env"
            }
        }

        stage('Run Python Tests') {
            steps {
                echo '🐍 Running Python CLI using existing venv...'
                sh """
                    ${VENV_PATH}/bin/python -m scripts.main
                """
            }
        }
    }

    post {
        always {
            echo "📦 Archiving reports if present..."
            archiveArtifacts artifacts: '**/reports/**/*', allowEmptyArchive: true
        }
        success {
            echo '🎉 Pipeline completed successfully!'
        }
        failure {
            echo '❌ Pipeline failed.'
        }
    }
}
