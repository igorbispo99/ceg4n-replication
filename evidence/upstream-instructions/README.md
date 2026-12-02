# rq-cegio-experiments

## Setup

###  Installing docker
#### CentOS

**Set up the repository**
```
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install docker-ce-20.10.17-3.el8 docker-ce-cli-20.10.17-3.el8 containerd.io docker-compose-plugin
```

**Install Docker Engine**
```
sudo yum install docker-ce docker-ce-cli containerd.io docker-compose-plugin
```

## Cloning project
```
git clone git@github.com:matosjr/ceg4n-experiments.git
```

or 

```
git clone https://github.com/matosjr/ceg4n-experiments.git
```

## Running Experiments


### ESBMC experiments

```
cd ceg4n-experiments
git fetch --all --prune
git checkout main
git pull

make down-up
make run verifier=esbmc benchmark=all
```

### NNEQUIV experiments
```
cd ceg4n-experiments
git fetch --all --prune
git checkout main
git pull

make down-up
make run verifier=nnequiv benchmark=all
```