# app/crawler.py
# =============================================================================
# WEB CRAWLER SERVICE
# =============================================================================
# This file provides a web crawler for extracting content from URLs.

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse


class WebCrawler:
    """
    Web crawler for extracting content from web pages.
    
    Usage:
        crawler = WebCrawler(max_depth=2, max_pages=10)
        results = crawler.crawl("https://example.com")
        single_result = crawler.crawl_single("https://example.com")
    """
    
    def __init__(self, max_depth=2, max_pages=10, same_domain_only=True):
        """
        Initialize the crawler with settings.
        
        Args:
            max_depth (int): How many levels deep to crawl
            max_pages (int): Maximum number of pages to fetch
            same_domain_only (bool): Whether to stay on the same domain
        """
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.same_domain_only = same_domain_only
        self.visited_urls = set()  # Track URLs we've already visited
        self.results = []  # Store the results of each page
    
    def fetch_page(self, url):
        """
        Fetch a single web page and extract its content.
        
        Args:
            url (str): The URL to fetch
            
        Returns:
            dict: {
                'title': Page title,
                'content': Clean text content,
                'links': List of links found on the page,
                'success': True/False,
                'error': Error message if failed
            }
        """
        try:
            # Send HTTP GET request with a user-agent header
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            # Parse the HTML content
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extract the page title
            title = soup.title.string if soup.title else url
            
            # Remove script and style tags (they contain code, not text)
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Get all text from the page
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            content = ' '.join(chunk for chunk in chunks if chunk)
            
            # Extract all links
            links = []
            for a_tag in soup.find_all('a', href=True):
                link = urljoin(url, a_tag['href'])
                links.append(link)
            
            return {
                'title': title,
                'content': content,
                'links': links,
                'success': True,
                'error': None
            }
            
        except Exception as e:
            return {
                'title': url,
                'content': '',
                'links': [],
                'success': False,
                'error': str(e)
            }
    
    def is_same_domain(self, url, base_url):
        """
        Check if a URL belongs to the same domain as the base URL.
        
        Args:
            url (str): The URL to check
            base_url (str): The base URL for comparison
            
        Returns:
            bool: True if same domain, False otherwise
        """
        url_parts = urlparse(url)
        base_parts = urlparse(base_url)
        return url_parts.netloc == base_parts.netloc
    
    def crawl_single(self, url):
        """
        Crawl just a single URL without following links.
        
        This is useful when the user just wants to add one page.
        
        Args:
            url (str): The URL to fetch
            
        Returns:
            dict: Page data dictionary
        """
        page_data = self.fetch_page(url)
        page_data['url'] = url
        return page_data
    
    def crawl(self, start_url):
        """
        Start crawling from a URL.
        
        This is the main method that orchestrates the crawling process.
        
        Args:
            start_url (str): The URL to start crawling from
            
        Returns:
            list: A list of page data dictionaries
        """
        # Reset state for a new crawl
        self.visited_urls = set()
        self.results = []
        
        # Queue of URLs to crawl: (url, depth)
        queue = [(start_url, 0)]
        
        # Continue while there are URLs to crawl and we haven't reached max_pages
        while queue and len(self.results) < self.max_pages:
            current_url, depth = queue.pop(0)  # FIFO
            
            # Skip if already visited
            if current_url in self.visited_urls:
                continue
            
            print(f"🔗 Crawling: {current_url} (depth: {depth})")
            
            # Mark as visited
            self.visited_urls.add(current_url)
            
            # Fetch the page
            page_data = self.fetch_page(current_url)
            page_data['url'] = current_url
            page_data['depth'] = depth
            self.results.append(page_data)
            
            # If we've reached max_depth, don't crawl further
            if depth >= self.max_depth:
                continue
            
            # Add links to the queue for crawling
            for link in page_data.get('links', []):
                # Skip if already visited
                if link in self.visited_urls:
                    continue
                
                # Check same domain restriction
                if self.same_domain_only and not self.is_same_domain(link, start_url):
                    continue
                
                # Add to queue with increased depth
                queue.append((link, depth + 1))
        
        return self.results


def extract_text_from_url(url, crawl_depth=0, max_pages=1):
    """
    Convenience function to extract text from a URL.
    
    This is the main function used by the routes.py file.
    
    Args:
        url (str): The URL to crawl
        crawl_depth (int): How deep to crawl (0 = just the page)
        max_pages (int): Max pages to fetch
        
    Returns:
        dict: {
            'success': True/False,
            'content': Extracted text content,
            'pages': List of page data,
            'error': Error message if failed
        }
    """
    try:
        # Create crawler with given settings
        crawler = WebCrawler(
            max_depth=crawl_depth,
            max_pages=max_pages,
            same_domain_only=True
        )
        
        # If depth is 0, just fetch one page
        if crawl_depth == 0 and max_pages == 1:
            result = crawler.crawl_single(url)
            if result['success']:
                return {
                    'success': True,
                    'content': result['content'],
                    'pages': [result],
                    'error': None
                }
            else:
                return {
                    'success': False,
                    'content': '',
                    'pages': [],
                    'error': result.get('error', 'Failed to fetch URL')
                }
        
        # Otherwise, crawl multiple pages
        results = crawler.crawl(url)
        
        # Combine content from all pages
        combined_content = ""
        for page in results:
            if page['success']:
                combined_content += f"\n--- Page: {page.get('title', page.get('url'))} ---\n"
                combined_content += page['content']
                combined_content += "\n"
        
        return {
            'success': len(results) > 0,
            'content': combined_content,
            'pages': results,
            'error': None if len(results) > 0 else "No pages were successfully crawled"
        }
        
    except Exception as e:
        return {
            'success': False,
            'content': '',
            'pages': [],
            'error': str(e)
        }