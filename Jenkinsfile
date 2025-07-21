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
        stage('Check Relevant Changes') {
            when {
                expression {
                    def changes = sh(
                        script: "git diff --name-only ${env.GIT_PREVIOUS_SUCCESSFUL_COMMIT} ${env.GIT_COMMIT}",
                        returnStdout: true
                    ).trim().split('\n')

                    return changes.any { it.startsWith('run/') }
                }
            }
            steps {
                echo "Changes detected under 'run/', proceeding with build."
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
