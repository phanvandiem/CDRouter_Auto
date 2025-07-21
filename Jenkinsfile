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

        stage('Run Stages If Relevant Changes Detected') {
            when {
                expression { env.HAS_RELEVANT_CHANGES == 'true' }
            }
            stages {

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
            archiveArtifacts artifacts: '**/reports/**/*', allowEmptyArchive: true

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
