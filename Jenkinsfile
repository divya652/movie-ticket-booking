pipeline {
  agent any
  options { disableConcurrentBuilds() }
  environment { TAG = "v${env.BUILD_NUMBER}" }
  triggers { pollSCM('H/2 * * * *') }
  stages {
    stage('Unit tests') {
      steps {
        sh '''
          python3 -m venv .venv
          .venv/bin/pip install -q -r backend/requirements-dev.txt -r selenium-tests/requirements.txt
          .venv/bin/pytest backend/tests -v
        '''
      }
    }
    stage('Build Docker images') {
      steps {
        sh '''
          docker build -t movie-backend:$TAG backend
          docker build -t movie-frontend:$TAG frontend
        '''
      }
    }
    stage('Load images into Minikube') {
      steps {
        sh '''
          minikube image load movie-backend:$TAG
          minikube image load movie-frontend:$TAG
        '''
      }
    }
    stage('Deploy to Kubernetes') {
      steps {
        script { env.DEPLOYING = 'true' }
        sh '''
          kubectl config use-context minikube
          bash k8s/create-secrets.sh
          kubectl apply -f k8s/mongodb.yaml
          kubectl rollout status deployment/mongodb --timeout=240s
          for f in backend frontend; do
            sed "s/__TAG__/$TAG/" k8s/$f.yaml | kubectl apply -f -
          done
          kubectl rollout status deployment/backend --timeout=180s
          kubectl rollout status deployment/frontend --timeout=180s
        '''
      }
    }
    stage('Selenium tests') {
      steps {
        sh '''
          kubectl port-forward service/frontend 18080:80 >/dev/null &
          PF=$!
          trap "kill $PF" EXIT
          for i in $(seq 30); do curl -sf http://localhost:18080 >/dev/null && break; sleep 1; done
          BASE_URL=http://localhost:18080 .venv/bin/pytest selenium-tests -v
        '''
      }
    }
  }
  post {
    failure {
      script {
        if (env.DEPLOYING == 'true') {
          echo 'Failed after deployment started, rolling back'
          sh '''
            kubectl rollout undo deployment/backend || echo "no previous backend version"
            kubectl rollout undo deployment/frontend || echo "no previous frontend version"
          '''
        }
      }
    }
    success { echo "Version ${env.TAG} is live" }
  }
}
