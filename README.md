# CineBook: Movie Ticket Booking with a DevOps pipeline

React + FastAPI + MongoDB, deployed with 5 DevOps tools.

```
git push -> GitHub -> Jenkins -> pytest -> Docker build -> Kubernetes (Minikube) -> Selenium
                                                                |
                                                  rollback if anything fails
```

| Tool | Job in this project | File |
|---|---|---|
| Git/GitHub | Stores the code; a new commit starts the pipeline | |
| Jenkins | Runs every stage automatically | `Jenkinsfile` |
| Docker | Packages frontend and backend as images | `*/Dockerfile`, `docker-compose.yml` |
| Kubernetes | Runs 2 frontend, 2 backend, 1 MongoDB pod | `k8s/` |
| Selenium | Books and cancels a ticket in a real browser after deploy | `selenium-tests/` |

Run all commands from the `movie-ticket-booking` folder.
On **Windows**, use Ubuntu in WSL2 for all commands, including Jenkins. On Mac/Linux use the normal terminal.

## Part 1: Run the app (10 minutes)
1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. Run `docker compose up --build`
3. Open http://localhost:3000, sign up and book a seat.
4. Stop with `Ctrl+C`, then `docker compose down`.

## Part 2: Run on Kubernetes by hand
Install [Minikube](https://minikube.sigs.k8s.io/docs/start/) and [kubectl](https://kubernetes.io/docs/tasks/tools/).

```bash
minikube start
docker build -t movie-backend:v0 backend
docker build -t movie-frontend:v0 frontend
minikube image load movie-backend:v0
minikube image load movie-frontend:v0
bash k8s/create-secrets.sh
kubectl apply -f k8s/mongodb.yaml
kubectl rollout status deployment/mongodb
sed "s/__TAG__/v0/" k8s/backend.yaml  | kubectl apply -f -
sed "s/__TAG__/v0/" k8s/frontend.yaml | kubectl apply -f -
kubectl get pods                               # wait until all are Running
kubectl port-forward service/frontend 8080:80  # open http://localhost:8080
```

## Part 3: Push to GitHub
Create an empty **public** repo on github.com (public means Jenkins needs no credentials), then:

```bash
git init -b main
git add .
git commit -m "Movie ticket booking with CI/CD"
git remote add origin https://github.com/YOUR_USERNAME/movie-ticket-booking.git
git push -u origin main
```

## Part 4: Jenkins
Jenkins must run **as your own user on your machine** (not in a container), so it can use your Docker and Minikube.

1. Install Java 21, Python 3.10+ (with venv), and Google Chrome (in WSL2, install Chrome inside Ubuntu).
2. Download `jenkins.war` (LTS) from https://www.jenkins.io/download/
3. Run `java -jar jenkins.war` and open http://localhost:8080 (stop the Part 2 port-forward first).
4. Unlock with the password shown in the terminal and choose **Install suggested plugins**.
5. **New Item -> Pipeline**. Under Pipeline choose **Pipeline script from SCM -> Git**, paste your repo URL, set branch to `*/main`, script path `Jenkinsfile`, and Save.
6. Make sure Docker and Minikube are running, then click **Build Now**. The first run is the slowest.

After the first build, Jenkins checks GitHub about every 2 minutes and builds new commits by itself.

## Part 5: Demo for your viva or interview
1. **Auto deploy:** change `Now showing` in `frontend/src/main.jsx` to `Now showing this week`, commit, push. Watch Jenkins deploy it (restart the port-forward to view it).
2. **Self healing:** `kubectl get pods`, then `kubectl delete pod <a-backend-pod>`. Run `kubectl get pods` again: Kubernetes has created a new one.
3. **Rollback:** change `Booking confirmed!` to `Done` in `main.jsx` and push. Selenium fails and Jenkins restores the previous version. Undo the change afterwards.

## Common problems
| Problem | Fix |
|---|---|
| `docker: command not found` in Jenkins | Start Jenkins from a terminal where `docker ps` works |
| `ErrImageNeverPull` | The image is not in Minikube. Run the `minikube image load` commands again |
| MongoDB keeps restarting | `kubectl logs deploy/mongodb`. Older CPUs without AVX need `mongo:4.4` |
| Login to MongoDB fails after recreating the secret | `kubectl delete deploy mongodb && kubectl delete pvc mongo-pvc` (this erases the data) |
| Selenium cannot find Chrome | Install Google Chrome on the machine that runs Jenkins |

## Common viva questions
- **How do you stop two people booking the same seat?** One atomic MongoDB update that only matches if none of the selected seats is already booked (`backend/app/main.py`, function `book`).
- **Why 2 replicas?** If one pod dies, the other keeps serving requests.
- **Why only 1 MongoDB pod?** It is a database with state. Multiple copies need a replica set.
- **Where are the passwords?** In a Kubernetes Secret generated on the cluster, never in Git. The value in `docker-compose.yml` is for local use only.
- **What happens if a bad version is pushed?** Unit test failures stop it before deployment. If Selenium fails after deployment, Jenkins runs `kubectl rollout undo`.
