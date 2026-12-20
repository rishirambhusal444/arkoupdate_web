<?php
declare(strict_types=1);
date_default_timezone_set('Asia/Kathmandu');
ini_set('display_errors','0');
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
function respond(int $code, array $data): never {
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
    exit;
}
set_exception_handler(function(Throwable $err) {
    error_log('Notice service error: '.get_class($err).' at line '.$err->getLine());
    respond(500,['error'=>'Notice service unavailable']);
});
$method=$_SERVER['REQUEST_METHOD']??'';
$cli=PHP_SAPI==='cli';
$localImport=$cli && ($argv[1]??'')==='--import';
if ($localImport) $method='POST';
if (!$cli && !in_array($method,['GET','POST'],true)) respond(405,[]);
$manual=!$cli && $method==='POST' && isset($_GET['import']);
$preview=$manual && $_GET['import']==='preview';
if ($manual && !$preview && $_GET['import']!=='publish') respond(400,[]);
if ($method==='POST') {
    $token=getenv($manual?'ARKO_IMPORT_TOKEN':'ARKO_TOKEN')?:'';
    if (!$localImport && (strlen($token)<32 || !hash_equals('Bearer '.$token,$_SERVER['HTTP_AUTHORIZATION']??''))) respond(401,[]);
    $limit=$manual?8000000:1000000;
    $raw=file_get_contents($localImport?'php://stdin':'php://input',false,null,0,$limit+1);
    if (strlen($raw)>$limit) respond(413,[]);
    $batch=json_decode($raw,true);
    if (!is_array($batch)||!array_is_list($batch)||count($batch)>($manual?5000:50) || ($manual && (!$batch || !str_starts_with(ltrim($raw),'[')))) respond(422,[]);
}
$sites=json_decode(file_get_contents(dirname(__DIR__).'/sources.json'),true,512,JSON_THROW_ON_ERROR);
$start=date('Y-m-d',strtotime('-6 days'));
$today=date('Y-m-d');
$file=dirname(__DIR__).'/notices.json';
if (!$cli && is_file($file)) {
    if ($method!=='GET') respond(405,['error'=>'Read-only JSON board']);
    $data=json_decode(file_get_contents($file),true,512,JSON_THROW_ON_ERROR);
    if (!is_array($data) || !array_is_list($data)) respond(503,[]);
    $rows=[];
    foreach ($data as $n) {
        $site=$sites[$n['source']??'']??null;
        if (!$site || !is_string($n['url']??null) || !is_string($n['date']??null)
            || $n['date']<$start || $n['date']>$today
            || !str_starts_with($n['url'],'https://'.parse_url($site['url'],PHP_URL_HOST).$site['prefix'])) continue;
        $rows[rtrim($n['url'],'/')]=$n;
    }
    respond(200,array_values($rows));
}
$db=new PDO(getenv('ARKO_DSN')?:'sqlite:'.dirname(__DIR__).'/board.sqlite',
    getenv('ARKO_USER')?:null,getenv('ARKO_PASSWORD')?:null,[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
$mysql=$db->getAttribute(PDO::ATTR_DRIVER_NAME)==='mysql';
$db->exec('CREATE TABLE IF NOT EXISTS arko_notices (id CHAR(64) PRIMARY KEY, published DATE NOT NULL, source_id VARCHAR(80) NOT NULL, headline TEXT NOT NULL, link TEXT NOT NULL, topic VARCHAR(50) NOT NULL)'.($mysql?' ENGINE=InnoDB DEFAULT CHARSET=utf8mb4':''));

$delete=$db->prepare('DELETE FROM arko_notices WHERE published < ?');
if ($method!=='POST') $delete->execute([$start]);
if ($cli && !$localImport && ($argv[1]??'')!=='--export') respond(200,['expired'=>$delete->rowCount()]);
if ($method==='POST') {
    $valid=[];
    $expired=0;
    foreach($batch as $row) {
        if (!is_array($row)) respond(422,[]);
        foreach(['source','title','url','date','topic'] as $field)
            if (!is_string($row[$field]??null)) respond(422,[]);
        $site=$sites[$row['source']]??null;
        $date=$row['date'];
        $url=$row['url'];
        $dt=DateTimeImmutable::createFromFormat('!Y-m-d',$date);
        if (!$site || !$dt || $dt->format('Y-m-d')!==$date || $date>$today ||
            strlen($url)>1200 || !str_starts_with($url,'https://'.parse_url($site['url'],PHP_URL_HOST).$site['prefix']) ||
            !preg_match('~^https://[a-z0-9.-]+/[a-zA-Z0-9/_.%-]+$~D',$url) || str_contains($url,'..') || preg_match('/%(?![89a-fA-F][0-9a-fA-F])/', $url) ||
            trim($row['title'])==='' || strlen($row['title'])>2000 ||
            !in_array($row['topic'],[$site['topic'],'Jobs','Services','Emergency','Education','Sports','Welfare','Budget','Elections','Procurement'],true)) respond(422,[]);
        if ($date<$start) {
            if (!$manual) respond(422,[]);
            ++$expired;
            continue;
        }
        $valid[]=[hash('sha256',rtrim($url,'/')),$date,$row['source'],$row['title'],$url,$row['topic']];
    }
    if ($preview) {
        $seen=[];
        $check=$db->prepare('SELECT 1 FROM arko_notices WHERE id=? AND published>=?');
        $items=[];
        foreach ($valid as [$id,$date,$source,$title,$link,$topic]) {
            if (isset($seen[$id])) continue;
            $seen[$id]=true;
            $check->execute([$id,$start]);
            if ($check->fetchColumn()) continue;
            $items[]=['title'=>$title,'date'=>$date,'office'=>$sites[$source]['office'],'url'=>$link,'topic'=>$topic];
        }
        respond(200,['items'=>$items,'duplicates'=>count($valid)-count($items),'expired'=>$expired]);
    }
    $db->beginTransaction();
    $delete->execute([$start]);
    $sql='INSERT INTO arko_notices(id,published,source_id,headline,link,topic) VALUES(?,?,?,?,?,?)';
    $stmt=$db->prepare($sql.($mysql?' ON DUPLICATE KEY UPDATE id=id':' ON CONFLICT(id) DO NOTHING'));
    $added=0;
    foreach($valid as $values){$stmt->execute($values);$added+=$stmt->rowCount();}
    $db->commit();
    respond(200,['accepted'=>count($valid),'inserted'=>$added,'expired'=>$expired]);
}
$out=[];
$stmt=$db->prepare('SELECT * FROM arko_notices WHERE published BETWEEN ? AND ? ORDER BY published DESC,id');
$stmt->execute([$start,$today]);
foreach($stmt as $row){
    $s=$sites[$row['source_id']]??null;
    if (!$s) continue;
    unset($s['prefix']);
    $out[]=array_merge($s,['source'=>$row['source_id'],'id'=>$row['id'],'title'=>$row['headline'],'ne'=>$row['headline'],
       'date'=>$row['published'],'dateLabel'=>$row['published'],'deadline'=>'','url'=>$row['link'],
       'topic'=>$row['topic'],'body'=>'','bodyNe'=>'','official'=>true]);
}
respond(200,$out);
