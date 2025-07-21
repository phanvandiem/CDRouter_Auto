pipeline {
    agent any

    options {
        timeout(time: 1, unit: 'HOURS')
        disableConcurrentBuilds()
        timestamps()
    }

    parameters {
        string(name: 'BRANCH', defaultValue: 'develop', description: 'Branch to build')
    }

    environment {
        REPO_URL = 'https://bitbucket.dasanns.com/scm/ats/cdrouter-automation.git'
        CREDENTIALS_ID = 'bitbucket' // your Jenkins credentials ID for Bitbucket
        VENV_PATH = '/home/jenkins/.venv' // adjust as needed
        ENV_FILE_SOURCE = '/home/jenkins/.env' // adjust as needed
    }

    stages {
        stage('Initialize') {
            steps {
                script {
                    // Declare global variable for gating
                    hasRelevantChanges = false
                }
            }
        }

        stage('Check Changes Under run/') {
            steps {
                script {
                    def prevCommit = env.GIT_PREVIOUS_SUCCESSFUL_COMMIT
                    def currCommit = env.GIT_COMMIT

                    if (!prevCommit || !currCommit) {
                        echo "No previous commit info available, proceeding with build by default."
                        hasRelevantChanges = true
                        return
                    }

                    def changes = sh(
                        script: "git diff --name-only ${prevCommit} ${currCommit}",
                        returnStdout: true
                    ).trim()

                    echo "Changed files:\n${changes}"

                    def changedFiles = changes.split('\n') as List

                    if (changedFiles.any { it.startsWith('run/') }) {
                        hasRelevantChanges = true
                        echo "✅ Relevant changes detected under 'run/'. Proceeding with pipeline."
                    } else {
                        echo "⚠️ No relevant changes under 'run/'. Skipping subsequent stages."
                    }
                }
            }
        }

        stage('Run Pipeline Steps') {
            when {
                expression { hasRelevantChanges }
            }
            steps {
                script {
                    echo '🧹 Cleaning workspace...'
                    cleanWs()

                    echo "🔄 Cloning branch '${params.BRANCH}' from ${REPO_URL}..."
                    checkout([
                        $class: 'GitSCM',
                        branches: [[name: "${params.BRANCH}"]],
                        userRemoteConfigs: [[
                            url: "${REPO_URL}",
                            credentialsId: "${CREDENTIALS_ID}"
                        ]]
                    ])

                    echo '📋 Copying .env file into workspace...'
                    sh "cp ${ENV_FILE_SOURCE} ${WORKSPACE}/.env"

                    echo '🐍 Running Python CLI using existing venv...'
                    sh """
                        ${VENV_PATH}/bin/python -m scripts.main
                    """
                }
            }
        }
    }
    }

    post {
        always {
            echo "📦 Archiving reports if present..."
            archiveArtifacts artifacts: '**/reports/**/*', allowEmptyArchive: true

            script {
                if (hasRelevantChanges) {
                    echo "✅ Pipeline executed due to relevant changes."
                } else {
                    echo "ℹ️ Pipeline skipped due to no relevant changes."
                }
            }
        }
        success {
            echo '🎉 Pipeline completed successfully!'
        }
        failure {
            echo '❌ Pipeline failed.'
        }
    }
}
