"""CI-only generated release branch. Uses a short-lived GITHUB_TOKEN, never a PAT."""
import base64,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
from tps_backup import BUILD_NUMBER,__version__
from tps_backup.manual_updates import FEED_NAME,digest,validate_notice
BRANCH='photo-import-online-releases'
REPOSITORY='TangaPhotoShop/tps-bulk-video-editor'
ROOT=Path(__file__).resolve().parent


def publish():
    if os.environ.get('GITHUB_REPOSITORY','').lower()!=REPOSITORY.lower() or os.environ.get('GITHUB_REF')!='refs/heads/photo-import-final-1-4-2-20261230':
        raise RuntimeError('Publishing is restricted to the importer release branch.')
    token=os.environ['GITHUB_TOKEN']
    header='AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+token).encode()).decode()
    print('::add-mask::'+header,flush=True)
    env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GIT_CONFIG_COUNT':'1','GIT_CONFIG_KEY_0':'http.https://github.com/.extraheader','GIT_CONFIG_VALUE_0':header}
    notice=validate_notice(json.loads((ROOT/'Update_Publishing'/FEED_NAME).read_text()))
    package=ROOT/'Update_Publishing'/notice['file']
    if notice['version']!=__version__ or notice['build']!=BUILD_NUMBER or package.stat().st_size!=notice['bytes'] or digest(package)!=notice['sha256']:
        raise RuntimeError('Build and release verification failed.')
    revision=os.environ.get('GITHUB_SHA','')
    if not re.fullmatch(r'[0-9a-f]{40}',revision):raise RuntimeError('Missing verified source revision.')
    with tempfile.TemporaryDirectory(prefix='tps-release-publish-') as directory:
        work=Path(directory)
        def git(*args,check=True):
            result=subprocess.run(['git',*args],cwd=work,env=env,capture_output=True,text=True)
            if check and result.returncode:
                raise RuntimeError('Release Git operation failed: '+result.stderr[-2000:].replace(token,'[redacted]').replace(header,'[redacted]'))
            return result
        git('init','--quiet');git('remote','add','origin','https://github.com/'+REPOSITORY+'.git')
        git('fetch','--depth=1','origin',BRANCH)
        expected=git('rev-parse','FETCH_HEAD').stdout.strip()
        old=git('show','FETCH_HEAD:releases/latest.json',check=False)
        if old.returncode==0:
            previous=validate_notice(json.loads(old.stdout))
            if previous['build']>BUILD_NUMBER:raise RuntimeError('Newer release already published; refusing downgrade.')
            if previous['build']==BUILD_NUMBER:
                if any(previous.get(k)!=notice.get(k) for k in ('version','file','sha256','bytes')):
                    raise RuntimeError('Version already published with different bytes. Bump version first.')
                print('Identical release already published.');return
        for name in ('service.py','Dockerfile','railway.json','.dockerignore'):shutil.copyfile(ROOT/'release_server'/name,work/name)
        releases=work/'releases';releases.mkdir();shutil.copyfile(package,releases/package.name)
        (releases/'latest.json').write_text(json.dumps(notice,indent=2),encoding='utf-8')
        (work/'SOURCE_REVISION.txt').write_text(revision+'\n',encoding='utf-8')
        git('config','user.name','TPS release build');git('config','user.email','releases@users.noreply.github.com')
        git('checkout','--orphan',BRANCH)
        git('add','--','service.py','Dockerfile','railway.json','.dockerignore','releases','SOURCE_REVISION.txt')
        git('commit','--quiet','-m','Verified TPS Photo Import v'+__version__)
        # Replace only this generated branch, with a lease and one current package.
        git('push','--force-with-lease=refs/heads/'+BRANCH+':'+expected,'origin','HEAD:refs/heads/'+BRANCH)
        print('Verified release v'+__version__+' published for Railway deployment.')

if __name__=='__main__':publish()
