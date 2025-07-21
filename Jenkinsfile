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
        HAS_RELEVANT_CHANGES = 'false'
    }


    stages {
        stage('Check Changes Under run/') {
            steps {
                script {
                    // Retrieve commit SHAs safely
                    def prevCommit = env.GIT_PREVIOUS_SUCCESSFUL_COMMIT
                    def currCommit = env.GIT_COMMIT

                    if (!prevCommit || !currCommit) {
                        echo "No previous commit info; proceeding with build."
                        env.HAS_RELEVANT_CHANGES = 'true'
                        return
                    }

                    def changes = sh(
                        script: "git diff --name-only ${prevCommit} ${currCommit}",
                        returnStdout: true
                    ).trim()

                    echo "Changed files:\n${changes}"

                    def changedFiles = changes.split('\n') as List

                    if (changedFiles.any { it.startsWith('run/') }) {
                        env.HAS_RELEVANT_CHANGES = 'true'
                        echo "Relevant changes detected under 'run/'."
                    } else {
                        env.HAS_RELEVANT_CHANGES = 'false'
                        echo "No relevant changes under 'run/'. Skipping subsequent stages."
                    }
                }
            }
        }
        
        stage('Cleanup Workspace') {
            when {
                expression { env.HAS_RELEVANT_CHANGES == 'true' }
            }
            steps {
                echo 'Cleaning previous workspace and old builds...'
                cleanWs()
            }
        }

        stage('Clone Repository') {
            when {
                expression { env.HAS_RELEVANT_CHANGES == 'true' }
            }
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
            when {
                expression { env.HAS_RELEVANT_CHANGES == 'true' }
            }
            steps {
                echo 'Copying .env file into workspace...'
                sh "cp ${ENV_FILE_SOURCE} ${WORKSPACE}/.env"
            }
        }

        stage('Run Python Tests') {
            when {
                expression { env.HAS_RELEVANT_CHANGES == 'true' }
            }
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
            // Archive reports if they exist
            archiveArtifacts artifacts: '**/reports/**/*', allowEmptyArchive: true

            // Summarize pipeline execution status clearly
            script {
                if (env.HAS_RELEVANT_CHANGES == 'true') {
                    echo "Pipeline executed due to relevant changes."
                } else {
                    echo "Pipeline skipped execution due to no relevant changes."
                }
            }
        }
        success {
            echo 'Pipeline completed successfully!'
        }
        failure {
            echo 'Pipeline failed.'
        }
    }
}
