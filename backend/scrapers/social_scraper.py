import requests
import json
import time
import re
from datetime import datetime, timedelta
from textblob import TextBlob
from langdetect import detect
import feedparser
from bs4 import BeautifulSoup
import threading
import schedule

class SocialMediaScraper:
    def __init__(self, app, db):
        self.app = app
        self.db = db
        self.keywords = [
            # English Keywords
            'fishing boat', 'sea rough', 'high waves', 'storm warning', 
            'coast guard', 'marine rescue', 'boat missing', 'cyclone',
            'tsunami', 'sea conditions', 'fishing alert', 'maritime',
            'chennai port', 'kanyakumari fishing', 'tamil nadu coast',
            'bay of bengal', 'arabian sea', 'fishing safety',
            
            # Tamil Keywords (romanized)
            'meen pidippu', 'kadal', 'puyal', 'alai', 'boat',
            'meenavar', 'kadalora', 'sunamee', 'katre',
            
            # Location Keywords
            'chennai marina', 'kanyakumari', 'puducherry', 'cuddalore',
            'rameswaram', 'thoothukudi', 'nagapattinam', 'karaikal'
        ]
        
        # Marine Safety Keywords for Classification
        self.emergency_keywords = [
            'emergency', 'urgent', 'rescue', 'missing', 'sos', 'help',
            'accident', 'collision', 'sinking', 'distress', 'mayday'
        ]
        
        self.weather_keywords = [
            'storm', 'cyclone', 'rough sea', 'high waves', 'wind',
            'rain', 'weather', 'forecast', 'alert', 'warning'
        ]
        
        self.safety_keywords = [
            'safety', 'caution', 'avoid', 'danger', 'risk', 'hazard',
            'advisory', 'prohibited', 'restricted'
        ]

    def scrape_reddit_posts(self):
        """Scrape Reddit for marine safety posts"""
        try:
            # Reddit JSON API (no authentication needed for public posts)
            subreddits = ['india', 'chennai', 'TamilNadu', 'Kerala', 'fishing']
            posts = []
            
            for subreddit in subreddits:
                url = f'https://www.reddit.com/r/{subreddit}/hot.json?limit=50'
                headers = {'User-Agent': 'INCOIS Marine Safety Bot 1.0'}
                
                response = requests.get(url, headers=headers, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    
                    for post in data['data']['children']:
                        post_data = post['data']
                        title = post_data.get('title', '').lower()
                        text = post_data.get('selftext', '').lower()
                        
                        # Check if post contains marine safety keywords
                        if self.contains_marine_keywords(title + ' ' + text):
                            posts.append({
                                'platform': 'Reddit',
                                'content': post_data.get('title', ''),
                                'text': post_data.get('selftext', ''),
                                'author': post_data.get('author', 'Anonymous'),
                                'url': f"https://reddit.com{post_data.get('permalink', '')}",
                                'created': datetime.fromtimestamp(post_data.get('created_utc', 0)),
                                'score': post_data.get('score', 0),
                                'subreddit': subreddit
                            })
                
                time.sleep(1)  # Rate limiting
            
            return posts
            
        except Exception as e:
            print(f"Error scraping Reddit: {str(e)}")
            return []

    def scrape_news_feeds(self):
        """Scrape RSS feeds from marine safety news sources"""
        try:
            news_feeds = [
                'http://pib.gov.in/rss/leng.aspx',  # PIB India
                'https://www.thehindu.com/news/national/tamil-nadu/?service=rss',
                'https://indianexpress.com/section/cities/chennai/feed/',
                'https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms'
            ]
            
            posts = []
            
            for feed_url in news_feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    
                    for entry in feed.entries[:20]:  # Get latest 20 entries
                        title = entry.get('title', '').lower()
                        summary = entry.get('summary', '').lower()
                        
                        # Check for marine safety content
                        if self.contains_marine_keywords(title + ' ' + summary):
                            posts.append({
                                'platform': 'News',
                                'content': entry.get('title', ''),
                                'text': entry.get('summary', ''),
                                'author': feed.feed.get('title', 'News Source'),
                                'url': entry.get('link', ''),
                                'created': datetime(*entry.get('published_parsed', time.gmtime())[:6]) if entry.get('published_parsed') else datetime.now(),
                                'verified': True  # News sources are verified
                            })
                            
                except Exception as e:
                    print(f"Error parsing feed {feed_url}: {str(e)}")
                    continue
                    
                time.sleep(2)  # Rate limiting
            
            return posts
            
        except Exception as e:
            print(f"Error scraping news feeds: {str(e)}")
            return []

    def scrape_government_alerts(self):
        """Scrape government marine safety alerts"""
        try:
            posts = []
            
            # INCOIS Official Bulletins
            try:
                url = 'https://incois.gov.in/portal/osf/osf.jsp'
                headers = {'User-Agent': 'INCOIS Marine Safety Scraper 1.0'}
                response = requests.get(url, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Look for bulletin content (this would need adjustment based on actual site structure)
                    bulletins = soup.find_all(['div', 'p'], class_=['bulletin', 'alert', 'warning'])
                    
                    for bulletin in bulletins[:10]:
                        content = bulletin.get_text().strip()
                        if content and len(content) > 50:
                            posts.append({
                                'platform': 'INCOIS',
                                'content': content[:200] + '...' if len(content) > 200 else content,
                                'author': 'INCOIS Official',
                                'url': url,
                                'created': datetime.now(),
                                'verified': True,
                                'priority': 'high'
                            })
                            
            except Exception as e:
                print(f"Error scraping INCOIS: {str(e)}")
            
            # IMD Weather Alerts
            try:
                url = 'https://mausam.imd.gov.in/responsive/districtWiseWarningBulletinReports.php'
                response = requests.get(url, timeout=10)
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Look for weather warnings
                    warnings = soup.find_all(['td', 'div'], string=re.compile('Tamil Nadu|Chennai|Kanyakumari|Cuddalore'))
                    
                    for warning in warnings[:5]:
                        content = warning.get_text().strip()
                        if content and 'sea' in content.lower():
                            posts.append({
                                'platform': 'IMD',
                                'content': content,
                                'author': 'India Meteorological Dept',
                                'url': url,
                                'created': datetime.now(),
                                'verified': True,
                                'priority': 'high'
                            })
                            
            except Exception as e:
                print(f"Error scraping IMD: {str(e)}")
            
            return posts
            
        except Exception as e:
            print(f"Error scraping government alerts: {str(e)}")
            return []

    def contains_marine_keywords(self, text):
        """Check if text contains marine safety keywords"""
        text = text.lower()
        return any(keyword in text for keyword in self.keywords)

    def classify_post_type(self, content):
        """Classify post type using NLP"""
        content_lower = content.lower()
        
        # Emergency classification
        emergency_score = sum(1 for word in self.emergency_keywords if word in content_lower)
        weather_score = sum(1 for word in self.weather_keywords if word in content_lower)
        safety_score = sum(1 for word in self.safety_keywords if word in content_lower)
        
        if emergency_score >= 2:
            return 'alert', emergency_score * 10
        elif weather_score >= 2:
            return 'weather', weather_score * 8
        elif safety_score >= 2:
            return 'safety', safety_score * 6
        else:
            return 'info', 5

    def analyze_sentiment(self, text):
        """Analyze sentiment to determine urgency"""
        try:
            blob = TextBlob(text)
            polarity = blob.sentiment.polarity
            
            if polarity < -0.5:
                return 'urgent'  # Very negative = urgent
            elif polarity < -0.2:
                return 'concern'  # Negative = concern
            else:
                return 'normal'  # Neutral/positive = normal
                
        except Exception as e:
            return 'normal'

    def scrape_all_sources(self):
        """Main scraping function that combines all sources"""
        print("🔍 Starting social media scraping...")
        
        all_posts = []
        
        # Scrape different sources
        print("📱 Scraping Reddit...")
        reddit_posts = self.scrape_reddit_posts()
        all_posts.extend(reddit_posts)
        
        print("📰 Scraping News Feeds...")
        news_posts = self.scrape_news_feeds()
        all_posts.extend(news_posts)
        
        print("🏛️ Scraping Government Alerts...")
        govt_posts = self.scrape_government_alerts()
        all_posts.extend(govt_posts)
        
        # Process and store posts
        processed_posts = []
        for post in all_posts:
            try:
                # Classify post type and priority
                post_type, priority_score = self.classify_post_type(post['content'])
                sentiment = self.analyze_sentiment(post['content'])
                
                # Determine severity based on keywords and sentiment
                if sentiment == 'urgent' or priority_score >= 20:
                    severity = 'critical'
                elif priority_score >= 15:
                    severity = 'high'
                elif priority_score >= 10:
                    severity = 'medium'
                else:
                    severity = 'low'
                
                processed_post = {
                    'content': post['content'][:500],  # Limit content length
                    'type': post_type,
                    'author': f"{post['author']} ({post['platform']})",
                    'author_type': 'external',
                    'platform': post['platform'],
                    'url': post.get('url', ''),
                    'verified': post.get('verified', False),
                    'sentiment': sentiment,
                    'severity': severity,
                    'priority_score': priority_score,
                    'location': 'Tamil Nadu Coast',
                    'likes': post.get('score', 0)
                }
                
                processed_posts.append(processed_post)
                
            except Exception as e:
                print(f"Error processing post: {str(e)}")
                continue
        
        # Store in database
        with self.app.app_context():
            from app import SocialPost
            
            for post_data in processed_posts:
                # Check if similar post already exists (prevent duplicates)
                existing = SocialPost.query.filter(
                    SocialPost.content.contains(post_data['content'][:100])
                ).first()
                
                if not existing:
                    post = SocialPost(
                        content=post_data['content'],
                        type=post_data['type'],
                        author=post_data['author'],
                        author_type=post_data['author_type'],
                        location=post_data['location'],
                        verified=post_data['verified'],
                        likes=post_data['likes']
                    )
                    
                    self.db.session.add(post)
            
            self.db.session.commit()
        
        print(f"✅ Scraped and processed {len(processed_posts)} posts")
        return len(processed_posts)

def start_scraping_service(app, db):
    """Start the background scraping service"""
    scraper = SocialMediaScraper(app, db)
    
    # Schedule scraping every 30 minutes
    schedule.every(30).minutes.do(scraper.scrape_all_sources)
    
    # Initial scrape
    scraper.scrape_all_sources()
    
    # Run scheduler in background
    def run_scheduler():
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    print("🔄 Social media scraping service started!")
