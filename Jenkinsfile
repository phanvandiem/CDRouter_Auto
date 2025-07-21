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
        CREDENTIALS_ID = 'bitbucket' // replace with your credentials ID
        VENV_PATH = '/home/jenkins/.venv' // adjust to your venv location
        ENV_FILE_SOURCE = '/home/jenkins/.env' // adjust to your .env location
    }


    stages {
        stage('Check Changes Under run/') {
            steps {
                script {
                    // Retrieve commit SHAs safely
                    def prevCommit = env.GIT_PREVIOUS_SUCCESSFUL_COMMIT
                    def currCommit = env.GIT_COMMIT

                    if (!prevCommit || !currCommit) {
                        echo "No previous commit info (first build or missing data). Proceeding with build."
                        return
                    }

                    echo "Previous Commit: ${prevCommit}"
                    echo "Current Commit: ${currCommit}"

                    // Get changed files
                    def changes = sh(
                        script: "git diff --name-only ${prevCommit} ${currCommit}",
                        returnStdout: true
                    ).trim()

                    echo "Changed files:\n${changes}"

                    def changedFiles = changes.split('\n') as List

                    // Check for changes under run/
                    def hasRelevantChanges = changedFiles.any { it.startsWith('run/') }

                    if (!hasRelevantChanges) {
                        echo "No changes under 'run/' detected. Exiting pipeline gracefully."
                        // Exit pipeline cleanly without marking as failure
                        currentBuild.result = 'SUCCESS'
                        // End the build
                        exit 0
                    } else {
                        echo "Changes under 'run/' detected. Proceeding with pipeline execution."
                    }
                }
            }
        }
        
        stage('Cleanup Workspace') {
            steps {
                echo 'Cleaning previous workspace and old builds...'
                cleanWs()
            }
        }

        stage('Clone Repository') {
            steps {
                echo "Cloning ${params.BRANCH} from ${REPO_URL}"
                git(
                    url: "${REPO_URL}",
                    branch: "${params.BRANCH}",
                    credentialsId: "${CREDENTIALS_ID}"
                )
            }
        }

        stage('Copy .env Configuration') {
            steps {
                echo 'Copying .env file into workspace...'
                sh "cp ${ENV_FILE_SOURCE} ${WORKSPACE}/.env"
            }
        }

        stage('Run Python Tests') {
            steps {
                echo 'Running Python CLI with existing venv...'
                // Use venv's python directly for clarity and avoiding "source"
                sh """
                    ${VENV_PATH}/bin/python -m scripts.main
                """
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: '**/reports/**/*', allowEmptyArchive: true
        }
        success {
            echo 'Pipeline completed successfully!'
        }
        failure {
            echo 'Pipeline failed.'
        }
    }
}
