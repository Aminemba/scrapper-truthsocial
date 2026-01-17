# WEB-SCRAPING

python .\export_last2days_with_comments_v1_4.py --handle realDonaldTrump --days 2 --max-comments 5000 --out trump_posts_2days_more_comments.json

 python .\export_last2days_with_comments_v1_5.py --handle realDonaldTrump --days 2 --max-comments 50 --debug-post-id 115906000981082082 --out test.json

python -c "import pathlib; t=pathlib.Path('debug_comments_115906000981082082.txt').read_text(encoding='utf-8'); print(t[:800]); print('---'); print(t.count('{'), t.count('}'))"
$env:PYTHONUTF8="1"
$env:PYTHONIOENCODING="utf-8"
truthbrush comments 115906000981082082 --includeall --onlyfirst 50
$env:TRUTHSOCIAL_TOKEN="Pd92zK_kbn3FIz3tJi2xhGqtBrSBpxryR3thwMXLs2M"
python .\export_last2days_with_comments.py --handle HANDLE --days 2 --max-comments 2000 --out posts_2days.json
truthbrush statuses HANDLE
Get-ChildItem Env:TRUTHSOCIAL* | Format-Table -AutoSize
Remove-Item Env:TRUTHSOCIAL_USERNAME -ErrorAction SilentlyContinue
Remove-Item Env:TRUTHSOCIAL_PASSWORD -ErrorAction SilentlyContinue
Remove-Item Env:TRUTHSOCIAL_TOKEN -ErrorAction SilentlyContinue
truthbrush statuses realDonaldTrump | Select-Object -First 3
truthbrush search --searchtype accounts realDonaldTrumptruthbrush statuses realDonaldTrump